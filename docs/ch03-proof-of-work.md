# Chapter 3 — Proof of work

## The idea

So far blocks are **free** — anyone can append instantly. Proof of work makes a
block *expensive to create but cheap to verify*. A block is valid only if its
hash, **read as a number**, is **below a target**:

```
block_hash(header)  <  target
```

Because SHA-256 is one-way and unpredictable, you can't *compute* a header that
hashes low — you can only **guess and check**. So a miner changes the throwaway
`nonce`, re-hashes, checks, and repeats millions of times until one lands below
target. That wasted CPU *is* the work; anyone verifies it with a **single** hash.

A low target shows up as **leading zeros** in the hash (a small number has zeros
on the left).

## The clever part: `bits` (compact target)

The target is a 256-bit number. Storing it in every header is wasteful, so
Bitcoin packs it into a 4-byte `bits` field — scientific notation for a big int:
`target = mantissa × 256^(exponent − 3)`. The top byte is the exponent; the low 3
bytes are the mantissa.

## The code — `consensus.py`

```python
DEFAULT_BITS = 0x1F00FFFF        # tuned small so a block mines in < 1s

def bits_to_target(bits: int) -> int:
    exponent = bits >> 24
    mantissa = bits & 0xFFFFFF
    if exponent <= 3:                        # tiny/zero targets -> right shift
        return mantissa >> (8 * (3 - exponent))
    return mantissa << (8 * (exponent - 3))

def hash_to_int(h: bytes) -> int:
    return int.from_bytes(h, "big")

def is_valid_pow(block) -> bool:             # cheap check anyone can run
    return hash_to_int(block_hash(block)) < bits_to_target(block.header.bits)

def mine(block, bits: int = DEFAULT_BITS) -> int:
    block.header.bits = bits
    target = bits_to_target(bits)
    nonce = 0
    while True:
        block.header.nonce = nonce
        if hash_to_int(block_hash(block)) < target:
            return nonce + 1                 # attempts made
        nonce += 1
```

Then we **close the "free blocks" gap** by adding a PoW check to `chain.add_block`:
a non-genesis block that fails `is_valid_pow` is rejected.

## Learner questions

**Q: I don't really know hex — can you show a dry run of a hash vs. the target?**
Hex is base-16: digits `0-9` then `a-f` (10–15); `ff` = 255, two hex chars = one
byte, a 32-byte hash = 64 hex chars. The key fact: **a hash is just a giant
number written in hex.** `0000…` on the left = small; `ffff…` = huge. So
`hash < target` is just comparing two big numbers, like `49 < 50`. A hash starting
`0000bfdc…` is ~1.3×10⁷² (just under a ~1.7×10⁷² target → valid); one starting
`ff12…` is ~1.1×10⁷⁷ (far above → rejected). Leading zeros = a number small enough
to pass.

**Q: How does changing the nonce *make* the hash have leading zeros?**
It doesn't "make" them — **you can't steer a hash.** SHA-256 has the *avalanche
effect*: change the input by one bit and the entire output changes randomly, with
no relationship to before. So each nonce is an independent random draw of a
77-digit number. Mining = **rolling the dice** (bumping the nonce) over and over,
*throwing away* every result that doesn't already start with zeros, until one
lucky roll does. Like flipping 14 coins until all land heads — you can't arrange
them, only re-flip. The pile of discarded losers *is* the burned electricity.

**Q: So where exactly is the "condition" that forces the zeros?**
It's one `if` inside a `while`: `if hash_to_int(...) < target: return`. The loop
physically can't exit until that comparison is `True`; every failing nonce falls
through to `nonce += 1` and loops again. We never check for "leading zeros" as
text — we check `number < target`; the zeros are just what a passing number looks
like.

**Q: How does the difficulty change?**
In *our* code (and in the Go tensor reference's `const Difficulty`), it **doesn't**
change automatically — you edit the constant (`DEFAULT_BITS`; lower target =
harder, each extra leading-zero bit *doubles* the work). The thing that changes it
automatically is **retargeting**: Bitcoin measures how long the last 2016 blocks
took and nudges the target so block time stays ~10 minutes regardless of how much
mining power joins. (We left retargeting hooks in `consensus.py` as an exercise.)

**Q: How did ETH and SOL get real market value, and could BlockCoin?**
Value = a **market** (an exchange where people trade it) + **demand** (utility +
scarcity + belief). ETH: an ICO set an initial price, exchanges enabled discovery,
and *usage* (ETH is the mandatory "gas" for every transaction) created recurring
demand. SOL: token sales + staking + a fast-cheap narrative. For your own coin,
the *market* part is easy (deploy an ERC-20/SPL token, seed a liquidity pool on a
DEX in minutes); the *demand* part is the entire hard problem of crypto. A
standalone L1 like BlockCoin can't be listed directly — exchanges live on
established chains — which is why most "new coins" are tokens on Ethereum/Solana,
not new L1s.

## Checkpoint

Mine a block and watch the hash come out with leading zeros (~26k guesses at
`DEFAULT_BITS`, well under a second). Bump the winning nonce by 1 and confirm
`is_valid_pow` flips to `False` — one wrong guess breaks it.
