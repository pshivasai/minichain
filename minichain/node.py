"""
node.py — Module 8: a peer-to-peer node (in-process simulation).

A Node bundles one participant's state: a chain, a mempool, and a few peers.
"Sending a message" here = calling a peer's receive_* method directly. When we
later swap to real networking, only those calls change into asyncio TCP sends;
the gossip LOGIC stays exactly the same.

Gossip rule (transactions): when a tx arrives, add it to my mempool; if it was
NEW (and valid), relay it to my peers. If I already had it, do nothing — that
"already had it -> stop" is what keeps gossip from looping forever.
"""

from .mempool import Mempool, apply_block_to_mempool, mine_block
from .serialize import block_hash


class Node:
    def __init__(self, name: str, chain):
        self.name = name
        self.chain = chain
        self.mempool = Mempool()
        self.peers: list["Node"] = []

    def connect(self, other: "Node") -> None:
        """Form a two-way peer link (idempotent)."""
        if other is not self and other not in self.peers:
            self.peers.append(other)
            other.peers.append(self)

    def receive_transaction(self, tx) -> None:
        """A tx arrived (from us or a peer). Add it; if newly accepted, relay.

        mempool.add returns True ONLY if the tx was new AND valid, so this one
        check gives us both de-duplication (don't re-relay what we've seen) and
        validity filtering (don't relay junk)."""
        if self.mempool.add(tx, self.chain):     # True => new & valid
            for peer in self.peers:
                peer.receive_transaction(tx)     # gossip onward

    # `submit` is just "receive a tx that originated locally" — same path.
    submit_transaction = receive_transaction

    def mine(self, miner_wallet):
        """Mine a block from our mempool, add it to our chain, then gossip it."""
        block = mine_block(self.chain, self.mempool, miner_wallet)  # adds + clears our pool
        for peer in self.peers:
            peer.receive_block(block)
        return block

    def receive_block(self, block) -> None:
        """A block arrived. Store it (even on a side branch); the chain's fork
        choice decides the active tip, reorganizing if this makes another branch
        heaviest. Then reconcile our mempool and relay."""
        if self.chain.get_block(block_hash(block)) is not None:
            return                                          # already have it -> stop
        old_tip = self.chain.last_hash()
        try:
            self.chain.add_block(block)                     # validates + fork choice
        except ValueError:
            return                                          # invalid / unknown parent
        apply_block_to_mempool(self.chain, self.mempool, old_tip)   # handles reorgs too
        for peer in self.peers:
            peer.receive_block(block)                       # gossip onward

    # --- initial block download (IBD): catching a fresh node up -----------

    def height(self) -> int:
        """Our current tip height."""
        return self.chain.get_block(self.chain.last_hash()).height

    def blocks_since(self, h: int) -> list:
        """Blocks above height `h`, oldest-first. This is what we SERVE to a
        peer that is catching up."""
        newer = [b for b in self.chain.iter_blocks() if b.height > h]
        newer.reverse()                                     # iter_blocks is newest-first
        return newer

    def sync_from(self, peer: "Node") -> None:
        """Download every block we're missing from `peer` and apply it. Applied
        oldest-first so each block extends our growing tip."""
        for block in peer.blocks_since(self.height()):
            self.receive_block(block)                       # validates + appends
