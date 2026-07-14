# Rollups — the scaling frontier (Layer 2)

## The problem

Every L1 node re-executes every transaction — that's what makes it trustless, but
it's also the bottleneck (Ethereum ≈ 15–30 tx/s). Bigger blocks would centralize
the network. So how do you scale without giving up L1 security?

## The rollup idea

Move **execution off-chain** to one machine, but keep **data and security on L1**.

1. A **sequencer** takes a batch of transactions off-chain.
2. It **executes them itself** — the state transition
   `old_root → apply(txs) → new_root` from the account model.
3. It **posts to L1**: the (compressed) transaction data + the new `state_root` +
   a claim the transition is valid.
4. **L1 never re-executes.** It records the batch and either verifies a tiny proof
   (ZK) or opens a challenge window (optimistic).

Thousands of L2 txs collapse into one small L1 footprint — that's the scaling win.

## "Inherits L1 security"

Because the data + root are on L1, the sequencer can't lie:

- **ZK rollups** (zkSync, StarkNet, Scroll): post a **validity proof** (SNARK/
  STARK) that mathematically proves `apply(txs, prev_root) == new_root`. L1
  verifies the small proof instantly. Fast; proving is heavy/complex.
- **Optimistic rollups** (Arbitrum, Optimism): **assume** the root is right, but
  anyone can submit a **fraud proof** in a challenge window (~7 days) to prove it
  wrong (and slash the sequencer). Cheap; withdrawals wait for the window.

Supporting cast: the **sequencer** (orders + executes), **data availability** (the
tx data must be published — on L1, via EIP-4844 **blobs**, or a DA layer like
Celestia — so anyone can reconstruct/verify), and the **state root** as the L1
anchor.

## The code — `rollup.py`

Built on the account model. The sequencer executes off-chain and emits batches; a
verifier reconstructs state and checks every claimed root.

```python
@dataclass
class Batch:
    prev_root: bytes
    new_root: bytes           # the root the sequencer CLAIMS
    txs: list
    def commitment(self):     # ~32 bytes posted to L1 (root transition + data hash)
        h = hashlib.sha256(); h.update(self.prev_root); h.update(self.new_root)
        for tx in self.txs:
            h.update(tx.signing_bytes()); h.update(tx.signature)
        return h.digest()

class Sequencer:              # runs L2 execution off-chain
    def __init__(self, genesis_alloc):
        self.state = _seed(genesis_alloc)
    def submit_batch(self, txs):
        prev = self.state.state_root()
        for tx in txs:
            self.state.apply(tx)                 # execute off-chain
        return Batch(prev, self.state.state_root(), list(txs))

def verify_batches(genesis_alloc, batches):      # L1's job
    state = _seed(genesis_alloc)
    for batch in batches:
        if state.state_root() != batch.prev_root:      # must chain onto the last
            return False
        try:
            for tx in batch.txs:
                state.apply(tx)                          # replay the transition
        except ValueError:
            return False                                 # invalid tx -> fraud
        if state.state_root() != batch.new_root:         # claimed != reality -> fraud
            return False
    return True
```

**Honesty note:** our verifier checks a batch by **re-executing** it. A real **ZK**
rollup replaces that replay with verifying a succinct proof (L1 does almost no
work); an **optimistic** rollup lets a watcher run this replay only if they
challenge. The *security claim* is identical — "these txs applied to `prev_root`
really produce `new_root`." We implement the reference version so the mechanism is
concrete and runnable.

## Learner questions

**Q: Execution is off-chain — so what does the rollup still need L1 for?**
Two things: **data availability** (post the tx data so anyone can reconstruct the
L2 state) and **settlement/verification** (commit the `state_root` and check the
proof / allow fraud challenges). L1 provides the security anchor; the sequencer
only provides speed.

**Q: Why publish the transaction *data*, not just the state root?**
If only the root were posted, the sequencer could withhold the data and no one
could reconstruct the state to *check* it (ZK) or *challenge* it (optimistic) — or
even withdraw. Publishing the data is what lets the security actually be enforced.
It's why "data availability" is a first-class problem (and why EIP-4844 added cheap
blob space for it).

**Q: How is this the "ZK/L2 frontier" I heard about?**
Exactly this: a ZK rollup is our sequencer + a real validity proof instead of
replay. The hard, specialized part is *generating* that proof (Circom/Noir/Halo2,
heavy math). You now understand what the proof is *proving* — a state transition
between two roots — which is the whole point.

## Checkpoint

Fund Alice with 100 on L2. Have the sequencer submit two batches of transfers;
each emits a `prev_root → new_root` and a tiny commitment (that's what posts to
L1). `verify_batches` returns `True`, final balances are correct, and 3 L2 txs
compressed into 2 commitments. Then tamper a batch's `new_root` → `verify_batches`
returns `False` — fraud caught.
