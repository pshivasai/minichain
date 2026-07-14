"""
mempool.py — Module 7: the pending-transaction pool + the mining loop.

The mempool is a waiting room: transactions that are valid but not yet in a
block sit here until a miner picks them up. `mine_block` is the loop that pulls
them out (highest fee first), pays the miner reward + fees, mines, and appends.

This is also the "inbox" that Module 8 (P2P) will fill when peers gossip
transactions to each other.
"""

from . import coin
from .chain import build_next_block
from .tx import new_coinbase
from .txbuild import transaction_fee, verify_transaction


class Mempool:
    def __init__(self):
        self.txs: dict[bytes, object] = {}       # txid -> Transaction

    def add(self, tx, chain) -> bool:
        """Accept a transaction if it's valid and doesn't conflict. Returns
        True if it entered the pool, False if rejected."""
        if tx.is_coinbase():
            return False                          # coinbases are made by miners, not submitted
        if tx.id in self.txs:
            return False                          # already have it
        if not verify_transaction(tx, chain):
            return False                          # fails Check A / Check B

        # double-spend guard: reject if any input is already claimed by a
        # transaction waiting in the pool.
        claimed = {(i.txid, i.out_index) for i in tx.inputs}
        for other in self.txs.values():
            for i in other.inputs:
                if (i.txid, i.out_index) in claimed:
                    return False                  # two pending txs spend the same coin

        self.txs[tx.id] = tx
        return True

    def all(self) -> list:
        return list(self.txs.values())

    def remove(self, txids) -> None:
        for txid in txids:
            self.txs.pop(txid, None)

    def __len__(self) -> int:
        return len(self.txs)


def mine_block(chain, mempool: Mempool, miner_wallet):
    """Assemble and mine the next block from the mempool.

    Picks pending txs highest-fee-first, pays the miner block_reward + fees via
    the coinbase, mines, appends to the chain, and clears those txs from the
    pool. Returns the new block."""
    height = chain.get_block(chain.last_hash()).height + 1

    # highest fee first (a real node also caps by block size; we take all)
    selected = sorted(mempool.all(),
                      key=lambda t: transaction_fee(t, chain), reverse=True)
    fees = sum(transaction_fee(t, chain) for t in selected)

    coinbase = new_coinbase(miner_wallet.public_key_hash(),
                            coin.block_reward(height) + fees, height)

    old_tip = chain.last_hash()
    block = build_next_block(chain, [coinbase] + selected)   # sets merkle + mines
    chain.add_block(block)                                    # validates (incl. fee rule)
    apply_block_to_mempool(chain, mempool, old_tip)           # confirmed txs leave the pool
    return block


def apply_block_to_mempool(chain, mempool: Mempool, old_tip: bytes) -> None:
    """After chain.add_block moved the tip from `old_tip`, reconcile the pool:
    txs in newly-connected blocks are now confirmed (remove them); txs in
    disconnected (orphaned) blocks were never really confirmed (put them back).

    For a plain extension this just removes the new block's txs. For a reorg it
    also RETURNS the orphaned blocks' transactions to the mempool."""
    new_tip = chain.last_hash()
    if new_tip == old_tip:
        return                                    # side branch stored; active chain unchanged

    disconnected, connected = chain.reorg_diff(old_tip, new_tip)
    for b in connected:                           # now confirmed -> drop from pool
        mempool.remove([t.id for t in b.transactions])
    for b in disconnected:                        # orphaned -> back to the pool
        for tx in b.transactions:
            if not tx.is_coinbase():              # (coinbase can't be re-mined as-is)
                mempool.add(tx, chain)
