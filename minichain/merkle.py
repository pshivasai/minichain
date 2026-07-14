"""
merkle.py — Module 6: fold all of a block's transactions into one 32-byte root.

The Merkle root goes in the header, so hashing the header (block_hash) now
commits to every transaction. Change one tx -> its id changes -> the pairing
hashes change up the tree -> the root changes -> the block hash changes.
"""

from .serialize import double_sha256


def merkle_root(txids: list[bytes]) -> bytes:
    """Build the tree bottom-up and return the single root hash.
    Empty block -> 32 zero bytes (a defined 'nothing here' value)."""
    if not txids:
        return b"\x00" * 32

    level = list(txids)                      # the leaves
    while len(level) > 1:
        if len(level) % 2 == 1:              # odd count -> duplicate the last
            level.append(level[-1])
        # hash each adjacent pair into the next level up
        level = [double_sha256(level[i] + level[i + 1])
                 for i in range(0, len(level), 2)]
    return level[0]


def block_merkle_root(block) -> bytes:
    """The Merkle root of a block = root over its transactions' ids."""
    return merkle_root([tx.id for tx in block.transactions])


# --- Merkle proofs (SPV) --------------------------------------------------

def merkle_proof(txids: list[bytes], index: int) -> list[tuple[bytes, str]]:
    """The sibling hashes needed to prove the leaf at `index` is in the tree.
    Each step is (sibling_hash, side) where side says which side the sibling is
    on ('left' or 'right') so the verifier concatenates in the right order."""
    proof = []
    level = list(txids)
    idx = index
    while len(level) > 1:
        if len(level) % 2 == 1:              # same odd-duplication rule as the root
            level.append(level[-1])
        if idx % 2 == 0:                     # leaf is on the left -> sibling is right
            proof.append((level[idx + 1], "right"))
        else:                                # leaf is on the right -> sibling is left
            proof.append((level[idx - 1], "left"))
        level = [double_sha256(level[i] + level[i + 1])
                 for i in range(0, len(level), 2)]
        idx //= 2                            # our position in the level above
    return proof


def verify_proof(leaf: bytes, proof: list[tuple[bytes, str]], root: bytes) -> bool:
    """Re-climb the tree from `leaf` using the sibling hashes; true if we land
    on `root`. This is all an SPV client runs — no other transactions needed."""
    h = leaf
    for sibling, side in proof:
        h = double_sha256(h + sibling) if side == "right" else double_sha256(sibling + h)
    return h == root


def block_merkle_proof(block, txid: bytes) -> list[tuple[bytes, str]]:
    """Proof that `txid` is in `block` (to check against the header's root)."""
    txids = [t.id for t in block.transactions]
    return merkle_proof(txids, txids.index(txid))
