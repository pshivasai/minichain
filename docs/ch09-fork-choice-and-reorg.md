# Chapter 9 — Fork choice & reorg

## The idea

Two miners can find a valid block at the **same height** at nearly the same
moment. Both are valid, both get gossiped — the chain has **forked**. Every node
must answer: *when there are two valid competing chains, which is real?*

Bitcoin's answer: **the chain with the most cumulative proof-of-work wins.** Not
"longest by block count" (that's only equivalent under constant difficulty) — the
most *total work*. Consequences:

- **Common ancestor**: the last block both branches share.
- **Reorg**: if you're on branch A but branch B becomes heavier, you *abandon* A
  back to the common ancestor and *adopt* B. A's blocks become **orphans**, and
  their transactions return to the **mempool**.
- **Ties**: keep the branch you saw **first** (don't churn).
- **Finality is probabilistic**: reversing a buried block means out-working the
  whole network to build a heavier branch — exponentially harder with depth.

## The code — fork-aware `add_block` (`chain.py`)

We store side branches too, track cumulative work per block, and activate the
heaviest tip. Switching branches *is* the reorg.

```python
def _block_work(bits) -> int:                # Bitcoin's per-block "chainwork"
    return (1 << 256) // (bits_to_target(bits) + 1)

def add_block(self, block) -> bytes:
    if not validate_block(self, block):
        raise ValueError("rejected: invalid block")
    h = block_hash(block)
    if block.height == 0:
        parent_work = 0
    else:
        pw = self._get(b"cw:" + block.header.prev_hash)
        if pw is None:
            raise ValueError("rejected: parent not found")   # orphan, no known parent
        parent_work = int(pw)
    cumulative_work = parent_work + _block_work(block.header.bits)
    self._put(h, serialize_block(block))
    self._put(b"cw:" + h, str(cumulative_work).encode())
    # fork choice: activate only if strictly heavier (ties keep first-seen)
    tip = self.last_hash()
    tip_work = int(self._get(b"cw:" + tip)) if tip else -1
    if cumulative_work > tip_work:
        self._put(LAST_KEY, h)
    return h
```

## Reorg mechanics (`reorg_diff` + `apply_block_to_mempool`)

When the tip moves to a different branch, we compute which blocks left and joined
the active chain, then fix the mempool: newly-confirmed txs leave, orphaned txs
return.

```python
# chain.py
def reorg_diff(self, old_tip, new_tip):
    old_hashes = set()
    h = old_tip
    while h:
        old_hashes.add(h); h = self.get_block(h).header.prev_hash or None
    connected = []
    h = new_tip
    while h and h not in old_hashes:
        b = self.get_block(h); connected.append(b); h = b.header.prev_hash or None
    ancestor = h
    disconnected = []
    h = old_tip
    while h and h != ancestor:
        b = self.get_block(h); disconnected.append(b); h = b.header.prev_hash or None
    return disconnected, connected

# mempool.py
def apply_block_to_mempool(chain, mempool, old_tip):
    new_tip = chain.last_hash()
    if new_tip == old_tip:
        return                                    # side branch; active chain unchanged
    disconnected, connected = chain.reorg_diff(old_tip, new_tip)
    for b in connected:
        mempool.remove([t.id for t in b.transactions])     # now confirmed
    for b in disconnected:
        for tx in b.transactions:
            if not tx.is_coinbase():
                mempool.add(tx, chain)                     # orphaned -> back to pool
```

## Learner questions

**Q: If a confirmed block can be orphaned by a reorg, can any transaction be
reversed?**
Only by building a **heavier** competing branch from before it — i.e.
out-mining the entire honest network. Work compounds per block, so reversing a
block buried under *k* more requires redoing all *k+1* faster than everyone
combined; the probability drops **exponentially** with depth. So finality is
*probabilistic*, not absolute.

**Q: That's why exchanges "wait for confirmations"?**
Exactly. A "confirmation" is one more block on top. Waiting for ~6 means waiting
until the reorg needed to reverse your deposit is effectively impossible.
Different assets pick different depths based on their hash power. This is the
answer to the very first exchange-integration question in the course.

**Q: What breaks this?**
A **51% attack** — an entity with the majority of hash power can *always* build
the heavier branch on demand. The whole security model rests on the assumption
that honest miners hold the majority.

## Checkpoint

Mine block A1 (miner A leads). Add a competing B1 at the same height — a tie, so
the tip stays on A. Extend B with B2 — now branch B has more work, and the chain
**reorgs**: the tip jumps to B2 and A's coins vanish from the active chain. Then
show the *mempool* reorg: a payment confirmed on branch A, once A is orphaned,
returns to the mempool ready to be re-mined.

---

## You've finished

Modules 0–9: a complete, networked, validating, fork-resolving blockchain with
its own currency — proof-of-work, real signatures, a UTXO ledger, a fee market,
peer-to-peer gossip over real TCP, and reorg handling. From here: Bitcoin Script,
a JSON-RPC API, difficulty retargeting, or the account-model/rollup bridge toward
Ethereum and L2s.
