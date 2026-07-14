# Chapter 1 — Hashing & serialization

## The idea

A block needs **two different byte-forms**, and confusing them is the #1 beginner
bug:

- **Its identity (the hash)** — a short fingerprint used to *link* blocks and to
  *mine*. Computed from the **header only**, never the transactions.
- **Its storage form (serialization)** — the *whole* block turned into bytes to
  save on disk or send over the wire, then rebuilt.

The critical rule for the hash: **the same header must produce the same bytes on
every machine, forever.** If two nodes serialize a header differently, they
compute different hashes and can never agree. So we pin an exact byte layout
ourselves instead of trusting a self-describing format.

## The Bitcoin way

Bitcoin hashes a fixed **80-byte header** with **double SHA-256**
(`SHA256(SHA256(header))`). We copy this exactly so the mental model transfers.

## The code — `serialize.py`

**(1) Identity:** pack the header into exactly 80 bytes (little-endian), then
double-hash.

```python
import hashlib, struct

def serialize_header(h) -> bytes:
    prev = h.prev_hash.rjust(32, b"\x00")[:32]   # force 32 bytes (genesis = zeros)
    root = h.merkle_root.rjust(32, b"\x00")[:32]
    blob = (struct.pack("<I", h.version) + prev + root
            + struct.pack("<III", h.timestamp, h.bits, h.nonce))
    assert len(blob) == 80
    return blob

def double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()

def block_hash(b) -> bytes:
    return double_sha256(serialize_header(b.header))   # HEADER only

def hash_hex(b) -> str:
    return block_hash(b).hex()
```

**(2) Storage:** the whole block ↔ JSON. JSON can't hold raw `bytes`, so every
bytes field becomes a hex string and back.

```python
import json

def block_to_dict(b) -> dict:
    return {
        "header": {"version": b.header.version,
                   "prev_hash": b.header.prev_hash.hex(),
                   "merkle_root": b.header.merkle_root.hex(),
                   "timestamp": b.header.timestamp,
                   "bits": b.header.bits, "nonce": b.header.nonce},
        "height": b.height,
        "transactions": [tx_to_dict(t) for t in b.transactions]}

def serialize_block(b) -> bytes:
    return json.dumps(block_to_dict(b), sort_keys=True).encode()

def deserialize_block(data: bytes):
    return block_from_dict(json.loads(data.decode()))
```

The trap to avoid: **the JSON bytes are never hashed.** `block_hash` calls
`serialize_header` (struct), never `serialize_block` (json). Two byte-forms, two
different jobs.

## Learner questions

**Q: What does `.digest()` do?**
`hashlib.sha256(b)` returns a hash *object* (a little machine), not the hash.
`.digest()` gives the result as **raw bytes** (32 for SHA-256, 20 for RIPEMD-160);
`.hexdigest()` gives the same as a hex string (twice as long, for humans). We use
`.digest()` because we do more math on the result.

**Q: Why hand-pack 80 bytes with `struct` instead of `json.dumps(header)` and
hashing that?**
Because `json.dumps` isn't guaranteed to produce identical bytes on every
machine: field order and whitespace can vary, and numbers (`29999` vs `29999.0` vs
`2.9999e4`) aren't pinned. Different bytes → different hash → no consensus. It's
also bloated (stores field *names*). `struct.pack` produces the exact same 80
bytes everywhere. **The hash is a consensus rule, so its input must be
byte-for-byte deterministic.**

**Q: Why is *only the header* hashed, not the height and transactions? Is it
because the data would get large?**
Size is the *secondary* reason. The main one: the header **already contains** the
transactions, via the `merkle_root` field (a single 32-byte fingerprint of them
all — Chapter 6). Change any transaction → the merkle root changes → the header
bytes change → the hash changes. So hashing the header *transitively* protects
every transaction; re-hashing them directly would be redundant. And the size
point matters for mining: a miner re-hashes the input **billions** of times, so a
constant 80-byte input keeps every attempt cheap. `height` is left out because
it's redundant — a block's position is already fixed by the `prev_hash` chain.

**Q: Is Bitcoin's header always 80 bytes? What about other chains?**
Bitcoin's is exactly 80 bytes (every field is fixed-width). But that's a
Bitcoin-specific choice. Ethereum's header is ~500+ bytes and **variable** —
because the account model needs *three* Merkle roots (state, transactions,
receipts) plus a 256-byte logs filter, and it's RLP-encoded and hashed with
Keccak-256, not double-SHA256. The fixed 80 bytes is a "UTXO + one root" luxury.

**Q: What does real Bitcoin (C++) use to serialize, and other chains?**
No serious chain uses JSON for hashing — each hand-defines a deterministic binary
format:

| Chain | Serialization | Hash |
|---|---|---|
| Bitcoin | custom binary (`serialize.h`), CompactSize length prefixes | double SHA-256 |
| Ethereum (exec) | RLP | Keccak-256 |
| Cosmos/Tendermint | Protobuf | SHA-256 |
| Solana / NEAR | Borsh ("Binary Object Representation Serializer **for Hashing**") | SHA-256 |
| Polkadot | SCALE | Blake2 |

They picked different codecs but the reason is identical to ours: the serialized
bytes are the hash input, and the hash is consensus.

**Q: `yield` in Python (used later for the chain iterator) works like `return`
but doesn't stop the loop — what's the equivalent in Go, Bitcoin, Ethereum?**
`yield` makes a **generator**: lazy iteration, "give me a cursor not the whole
list." It's *not* the same as Go goroutines (those are concurrency). The
generator pattern is: Go pre-1.23 → an explicit iterator struct with a `Next()`
method (this is what the tensor reference does); Go 1.23+ → `range`-over-func (a
true `yield`); C++/Bitcoin → STL iterators, or just following `pprev` pointers in
the in-memory block index; geth → `Next()` interfaces + channels for streaming.
Same universal idea — walk data one item at a time so a 500 GB chain fits in a few
KB of memory.

## Checkpoint

Build a block, print `block_hash(b).hex()`, then `deserialize_block(
serialize_block(b))` and re-hash — the two hashes must **match**. That proves a
block survives the storage round-trip unchanged.
