# Chapter 6 — Merkle trees & full validation

## The idea

Back in Chapter 2 we saw that editing a transaction went *undetected*, because
the header didn't commit to the transactions. A **Merkle tree** fixes that: it
folds all of a block's transaction ids into one 32-byte **root** stored in the
header. Since the block's hash is over the header, changing any transaction now
changes the block's hash.

```
        ROOT
       /    \
     H12      H34
    /  \     /  \
  txA txB  txC txD
```

Hash the leaves in pairs, then those pairs, until one root remains (duplicate the
last if a level is odd — Bitcoin's rule). Bonus: a *tree* lets a light client
prove one transaction is included with only ~log₂(n) hashes (SPV).

## The code — `merkle.py`

```python
from .serialize import double_sha256

def merkle_root(txids):
    if not txids:
        return b"\x00" * 32
    level = list(txids)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])                     # duplicate last
        level = [double_sha256(level[i] + level[i+1])
                 for i in range(0, len(level), 2)]
    return level[0]

def block_merkle_root(block):
    return merkle_root([tx.id for tx in block.transactions])

def merkle_proof(txids, index):                          # SPV: sibling hashes
    proof, level, idx = [], list(txids), index
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        if idx % 2 == 0:
            proof.append((level[idx + 1], "right"))
        else:
            proof.append((level[idx - 1], "left"))
        level = [double_sha256(level[i] + level[i+1]) for i in range(0, len(level), 2)]
        idx //= 2
    return proof

def verify_proof(leaf, proof, root):
    h = leaf
    for sibling, side in proof:
        h = double_sha256(h + sibling) if side == "right" else double_sha256(sibling + h)
    return h == root
```

We wire the root into the header (in `build_next_block` and genesis) *before*
mining, so the block's hash covers it.

## Full validation — `validate.py`

The single gatekeeper, wired into `add_block`, so the chain finally **rejects bad
blocks** (closing the "adds unconditionally" gap):

```python
def validate_block(chain, block) -> bool:
    if block.height > 0 and not is_valid_pow(block):          # 1. proof of work
        return False
    for tx in block.transactions:                             # 2. tx id honest
        if tx.id != tx.hash():
            return False
    if block_merkle_root(block) != block.header.merkle_root:  # 3. root matches
        return False
    coinbases = [t for t in block.transactions if t.is_coinbase()]
    if len(coinbases) != 1 or not block.transactions[0].is_coinbase():   # 4. coinbase
        return False
    total_fees = sum(transaction_fee(t, chain)
                     for t in block.transactions if not t.is_coinbase())
    minted = sum(o.value for o in block.transactions[0].outputs)
    if minted > coin.block_reward(block.height) + total_fees:  # 5. no over-mint
        return False
    for tx in block.transactions:                              # 6. every spend valid
        if not tx.is_coinbase() and not verify_transaction(tx, chain):
            return False
    return True
```

## Learner questions

**Q: I tampered a transaction, but the merkle root check *still passed*. Why?**
Because `block_merkle_root` builds the root from each transaction's stored `id`,
and editing a transaction's *value* doesn't update its stale `id`. So the root —
computed over the old ids — didn't move. This reveals that the header committing
to tx **ids** isn't enough alone; you need a **second rule**: every `tx.id` must
equal its recomputed `hash()`. Together they're airtight:

| Attack | `tx.id == hash()`? | root matches? | Caught by |
|---|---|---|---|
| edit a tx, leave its id | ❌ | ✅ | **Rule 1** |
| edit a tx *and* fix its id | ✅ | ❌ | **Rule 2** |
| edit tx, fix id, fix header root | ✅ | ✅ | block hash changes → link/PoW breaks |

Defeat one rule and the next catches you.

**Q: Why a tree instead of just hashing all the transactions together?**
A flat hash would prove "these exact txs are here" but couldn't prove *one* tx is
included without all of them. The tree lets you prove membership with only the
sibling hashes on the path to the root — **~log₂(n)** hashes. For a block of
1,000,000 txs, that's ~20 hashes instead of a million.

**Q: How can an SPV (light) client *trust* the root it checks against?**
The root lives in the block **header**, and the header is what proof-of-work was
burned on. To forge a root you'd have to redo the mining. So a phone wallet stores
only the tiny headers, and a Merkle proof of ~20 hashes convinces it a payment is
in a block — without downloading the block.

## Checkpoint

Build a block with a couple of transactions; confirm `block_merkle_root(block)`
equals `header.merkle_root`. Tamper a transaction and confirm a validator catches
it (via the id-check or the root-check). Then generate a Merkle proof for one
transaction and verify it against the header root with `verify_proof` — using only
that one tx and a handful of sibling hashes.
