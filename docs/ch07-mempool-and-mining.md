# Chapter 7 — Mempool & mining loop

## The idea

Until now *you* hand-picked which transactions go in a block. Real nodes don't:
pending transactions arrive, wait in a **mempool** (a validated waiting room), and
a miner **selects them by fee**, assembles a block, and mines it. This also
introduces the real economic loop — **fees**:

```
fee = sum(inputs) − sum(outputs)
```

Whatever a sender doesn't send and doesn't keep as change, the miner collects. So
the coinbase pays `block_reward(height) + total_fees`.

## The fee reader — `txbuild.py`

```python
def transaction_fee(tx, chain) -> int:
    if tx.is_coinbase():
        return 0
    in_sum = sum(find_transaction(chain, i.txid).outputs[i.out_index].value
                 for i in tx.inputs)
    out_sum = sum(o.value for o in tx.outputs)
    return in_sum - out_sum
```

Adding fees also *forces* a change in the validator (a systems-connect lesson):
Chapter 6's rule 5 becomes "coinbase ≤ `block_reward + total_fees`."

## The code — `mempool.py`

```python
class Mempool:
    def __init__(self):
        self.txs = {}                                   # txid -> Transaction

    def add(self, tx, chain) -> bool:
        if tx.is_coinbase():        return False        # miners make these, not submitters
        if tx.id in self.txs:       return False        # already have it
        if not verify_transaction(tx, chain): return False   # Check A / B
        claimed = {(i.txid, i.out_index) for i in tx.inputs}
        for other in self.txs.values():                 # double-spend guard
            for i in other.inputs:
                if (i.txid, i.out_index) in claimed:
                    return False
        self.txs[tx.id] = tx
        return True

    def all(self):            return list(self.txs.values())
    def remove(self, txids):  [self.txs.pop(t, None) for t in txids]
    def __len__(self):        return len(self.txs)


def mine_block(chain, mempool, miner_wallet):
    height = chain.get_block(chain.last_hash()).height + 1
    selected = sorted(mempool.all(),                     # highest fee first
                      key=lambda t: transaction_fee(t, chain), reverse=True)
    fees = sum(transaction_fee(t, chain) for t in selected)
    coinbase = new_coinbase(miner_wallet.public_key_hash(),
                            coin.block_reward(height) + fees, height)
    old_tip = chain.last_hash()
    block = build_next_block(chain, [coinbase] + selected)
    chain.add_block(block)
    apply_block_to_mempool(chain, mempool, old_tip)      # confirmed txs leave the pool
    return block
```

`apply_block_to_mempool` reconciles the pool after the tip moves — it removes
newly-confirmed txs, and (from Chapter 9) *returns* orphaned txs on a reorg. For a
plain extension it just drops the mined block's txs.

## Learner questions

**Q: Why does a miner *want* to include my transaction, and what happens as the
block reward halves to zero?**
The incentive is the **fee** — the coinbase pays `reward + fees`, so every
fee-paying tx is extra income, and miners pack the highest-fee ones first. As the
block reward halves toward zero over decades, **fees become the *entire* reason to
mine.** That's the planned long-term security model (and an open debate: are fees
alone enough?). BlockCoin inherits the same trajectory from `coin.py`.

**Q: Why must the mempool reject a second transaction spending the same coin?**
A coin can be spent only once, but both txs might be individually valid
(correctly signed). If the pool kept both, a miner could put both in a block and
**double-spend**. Rejecting the duplicate at the door guarantees at most one
spender per coin survives to be mined.

**Q: Is our fee/mempool exactly like Bitcoin's?**
No — real mempools also **cap block size** (highest fee-*per-byte* wins, which is
why fees spike when blocks fill), **evict** stale low-fee txs, and support
**replace-by-fee**. We also don't yet let a mempool tx spend another mempool tx's
output (only confirmed coins). Fine for learning.

## Checkpoint

Watch a transaction's whole life: Alice submits a payment with a 1 BLC fee → it
sits in the mempool → `mine_block` drains the pool, pays the miner `reward + 1` →
the tx leaves the pool → Bob's balance appears. Also confirm a double-spend is
refused entry to the pool.
