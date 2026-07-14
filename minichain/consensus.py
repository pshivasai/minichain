"""
consensus.py — Module 3: Proof of Work.

A block is valid only if its header hash, read as a 256-bit number, is BELOW a
target. Hashing is one-way, so the only way to get there is to grind the nonce
and re-hash until you get lucky. That burned CPU is the "work"; verifying it is
a single hash. Expensive to make, cheap to check — that asymmetry is PoW.
"""

from .block import Block
from .serialize import block_hash

# Compact difficulty target, Bitcoin's "nBits" format. Tuned small so a block
# mines in well under a second on a laptop. Bitcoin's easiest ever was
# 0x1d00ffff; ours is a hair easier so the demo is snappy.
DEFAULT_BITS = 0x1F00FFFF


def bits_to_target(bits: int) -> int:
    """Decode the 4-byte compact form into the full 256-bit target integer.
    top byte = exponent, low 3 bytes = mantissa;  target = mantissa*256^(exp-3).

    Bitcoin allows exponent <= 3 (tiny/zero targets), which means a NEGATIVE
    power of 256 — a right shift, not a left shift. Handle both so a malformed
    header (e.g. bits=0) yields target 0 instead of crashing."""
    exponent = bits >> 24
    mantissa = bits & 0xFFFFFF
    if exponent <= 3:
        return mantissa >> (8 * (3 - exponent))
    return mantissa << (8 * (exponent - 3))         # 256^n == 1 << (8*n)


def hash_to_int(h: bytes) -> int:
    """Read the 32-byte hash as one big number so we can compare it to target.
    (Big-endian here; Bitcoin uses little-endian, which is why its DISPLAYED
    hashes are the ones with leading zeros — see the notes.)"""
    return int.from_bytes(h, "big")


def is_valid_pow(block: Block) -> bool:
    """Cheap check anyone can run: does this block's hash beat its own target?"""
    return hash_to_int(block_hash(block)) < bits_to_target(block.header.bits)


def mine(block: Block, bits: int = DEFAULT_BITS) -> int:
    """Grind `nonce` from 0 upward until the header hashes below target.
    Mutates the block's header (sets bits + the winning nonce). Returns how
    many attempts it took (so you can *see* the work)."""
    block.header.bits = bits
    target = bits_to_target(bits)
    nonce = 0
    while True:
        block.header.nonce = nonce
        if hash_to_int(block_hash(block)) < target:
            return nonce + 1          # attempts made
        nonce += 1


# ---------------------------------------------------------------------------
# Difficulty retargeting (Module 3, Option A)
# ---------------------------------------------------------------------------

# Bitcoin retargets every 2016 blocks toward a 10-minute block time. We use
# tiny numbers so a retarget is visible in a short run.
ADJUST_INTERVAL = 10        # retarget every N blocks
TARGET_BLOCK_TIME = 5       # desired seconds per block
EXPECTED_TIMESPAN = ADJUST_INTERVAL * TARGET_BLOCK_TIME   # how long N blocks SHOULD take

# The floor on difficulty: the chain may never get easier than its starting
# point (target may never exceed this). Same idea as Bitcoin's powLimit.
MAX_TARGET = bits_to_target(DEFAULT_BITS)


def target_to_bits(target: int) -> int:
    """Inverse of bits_to_target: pack a 256-bit target back into compact form.
    (Mechanical codec — the concept is in calculate_next_bits, not here.)"""
    if target <= 0:
        return 0
    nbytes = (target.bit_length() + 7) // 8
    if nbytes <= 3:
        mantissa = target << (8 * (3 - nbytes))
    else:
        mantissa = target >> (8 * (nbytes - 3))
    if mantissa & 0x800000:            # top bit set would look negative -> normalize
        mantissa >>= 8
        nbytes += 1
    return (nbytes << 24) | mantissa
# blockchain - foundations - wallet, how data in blockchain