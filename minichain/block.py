"""
block.py — the block and its header.

Design decision (carried from the handoff):
  The header is a SEPARATE struct from the body. Fork choice (Module 8) and SPV
  (Module 5) need to hash and transfer headers ALONE, without the transactions.
  `height` is stored explicitly on the block so two competing chains can be
  compared without walking either one to the genesis.

Hashing/serialization is intentionally NOT here yet — that's Module 1.
Right now this file just defines the shapes.
"""

from dataclasses import dataclass, field

from .tx import Transaction


@dataclass
class BlockHeader:
    """The 6 fields that define a block's identity. Mining varies `nonce`
    (and re-times `timestamp`) until hash(header) < target implied by `bits`."""
    version: int
    prev_hash: bytes     # links to the previous block's hash — the "chain"
    merkle_root: bytes   # one fingerprint summarizing every tx in the body
    timestamp: int
    bits: int            # difficulty target in compact form (Module 2)
    nonce: int


@dataclass
class Block:
    header: BlockHeader
    height: int
    transactions: list[Transaction] = field(default_factory=list)
