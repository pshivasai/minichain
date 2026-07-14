"""
rollup.py — Module 13: a toy rollup (Layer 2), the scaling frontier.

A rollup executes transactions OFF-CHAIN (one machine, the sequencer) and posts
to L1 only: the batch's transaction data, the resulting state root, and a claim
that the transition is valid. L1 never re-executes — it just checks the claim.

Built on the Module 12 account model: a batch is exactly a state transition
`prev_root -> apply(txs) -> new_root`.

HONESTY NOTE: our verifier below checks a batch by RE-EXECUTING it. A real ZK
rollup replaces that replay with verifying a tiny cryptographic proof (so L1 does
almost no work); an optimistic rollup lets a watcher run this replay only if they
challenge. The *security claim* established is identical — "these txs applied to
prev_root really do produce new_root." We implement the reference version so the
mechanism is concrete and runnable.
"""

import hashlib
from dataclasses import dataclass

from .account import AccountState


@dataclass
class Batch:
    prev_root: bytes         # L2 state root before this batch
    new_root: bytes          # L2 state root the sequencer CLAIMS after it
    txs: list                # the transactions (posted for data availability)

    def commitment(self) -> bytes:
        """~32 bytes the sequencer posts to L1: the root transition + a hash of
        the batch data. On your BlockCoin L1 this would live inside a normal
        transaction; thousands of L2 txs collapse into this one commitment."""
        h = hashlib.sha256()
        h.update(self.prev_root)
        h.update(self.new_root)
        for tx in self.txs:
            h.update(tx.signing_bytes())
            h.update(tx.signature)
        return h.digest()


def _seed(genesis_alloc: dict[bytes, int]) -> AccountState:
    state = AccountState()
    for addr, amount in genesis_alloc.items():
        state.credit(addr, amount)
    return state


class Sequencer:
    """Runs L2 execution off-chain and produces batches to post to L1."""

    def __init__(self, genesis_alloc: dict[bytes, int]):
        self.genesis_alloc = dict(genesis_alloc)
        self.state = _seed(genesis_alloc)

    def submit_batch(self, txs) -> Batch:
        prev_root = self.state.state_root()
        for tx in txs:
            self.state.apply(tx)                     # execute off-chain
        return Batch(prev_root, self.state.state_root(), list(txs))


def verify_batches(genesis_alloc: dict[bytes, int], batches) -> bool:
    """L1's job: reconstruct L2 state from the posted genesis + batch data and
    confirm every claimed new_root is honest. Any lie (a bad tx, or a claimed
    root that doesn't match reality) is caught here."""
    state = _seed(genesis_alloc)
    for batch in batches:
        if state.state_root() != batch.prev_root:    # batch must chain onto the last
            return False
        try:
            for tx in batch.txs:
                state.apply(tx)                       # replay the transition
        except ValueError:
            return False                              # an invalid tx -> fraud
        if state.state_root() != batch.new_root:      # claimed root != reality -> fraud
            return False
    return True
