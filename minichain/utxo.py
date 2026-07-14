"""
utxo.py — Module 5: finding unspent outputs and computing balances.

There is no "balance" stored anywhere. To answer "how much does this address
own?" we scan the whole chain, collect every output, remove the ones that were
later spent, and sum what's left and locked to that address.

We walk the chain NEWEST -> OLDEST (chain.iter_blocks). That order matters: an
output is spent by a LATER transaction, so by the time we reach the block that
CREATED an output, we've already recorded any input that spent it — and can
skip it.
"""

from .tx import Transaction


def find_utxos(chain) -> dict[bytes, dict[int, "TxOutput"]]:
    """Return every unspent output as {txid: {out_index: TxOutput}}."""
    spent: dict[bytes, set[int]] = {}      # txid -> {indexes already spent}
    utxos: dict[bytes, dict[int, object]] = {}

    for block in chain.iter_blocks():
        for tx in block.transactions:
            txid = tx.id
            # collect this tx's outputs that haven't been spent by a later tx
            for idx, out in enumerate(tx.outputs):
                if idx in spent.get(txid, set()):
                    continue
                utxos.setdefault(txid, {})[idx] = out
            # record the outputs THIS tx spends (coinbase spends nothing)
            if not tx.is_coinbase():
                for inp in tx.inputs:
                    spent.setdefault(inp.txid, set()).add(inp.out_index)

    return utxos


def balance(chain, pub_key_hash: bytes) -> int:
    """Sum of all unspent outputs locked to this pubkey hash (in blox)."""
    total = 0
    for outs in find_utxos(chain).values():
        for out in outs.values():
            if out.pub_key_hash == pub_key_hash:
                total += out.value
    return total

def find_spendable_outputs(chain, pub_key_hash: bytes, amount: int) -> tuple[int, dict]:
    """Pick UTXOs locked to pub_key_hash until their sum >= amount.
    Return (accumulated_total, {txid: [out_indexes to spend]})."""
    acc = 0
    spendable = {}                                  # txid -> [indexes we'll spend]
    for txid, outs in find_utxos(chain).items():    # .items() -> (txid, {idx: out})
        for idx, out in outs.items():               # .items() -> keep the index!
            if out.pub_key_hash == pub_key_hash:
                acc += out.value
                spendable.setdefault(txid, []).append(idx)   # remember WHICH output
                if acc >= amount:
                    return acc, spendable            # enough -> stop both loops
    return acc, spendable  

# 10 classes - 