"""
serialize.py — Module 1: a block's two byte-forms.

  (1) IDENTITY  -> hash of the 80-byte header only  (links + mining)
  (2) STORAGE   -> whole block as JSON               (disk + wire)

Keep these two ideas separate in your head; almost every beginner bug here
comes from confusing "the hash" with "the serialized block".
"""

import hashlib
import json
import struct

from .block import Block, BlockHeader
from .tx import Transaction, TxInput, TxOutput


# ---------------------------------------------------------------------------
# (1) IDENTITY: the fixed 80-byte header layout + double SHA-256
# ---------------------------------------------------------------------------

def serialize_header(h: BlockHeader) -> bytes:
    """Pack the header into EXACTLY 80 bytes, little-endian — Bitcoin's layout.

    Why fixed + manual (not json/pickle): every node on earth must turn the
    same header into the same bytes, or they'd compute different hashes and
    never agree. A self-describing format could vary by library/version; a
    hand-pinned byte layout cannot.
    """
    prev = h.prev_hash.rjust(32, b"\x00")[:32]    # force 32 bytes (genesis = zeros)
    root = h.merkle_root.rjust(32, b"\x00")[:32]
    blob = (
        struct.pack("<I", h.version)          # 4  bytes, unsigned little-endian
        + prev                                # 32 bytes
        + root                                # 32 bytes
        + struct.pack("<III", h.timestamp, h.bits, h.nonce)  # 4 + 4 + 4
    )
    assert len(blob) == 80, f"header must be 80 bytes, got {len(blob)}"
    return blob


def double_sha256(data: bytes) -> bytes:
    """SHA256(SHA256(data)) — Bitcoin hashes twice to blunt certain
    length-extension attacks. One SHA-256 would honestly be fine for us, but
    we match Bitcoin so your mental model transfers."""
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def block_hash(b: Block) -> bytes:
    """A block's identity = double SHA-256 of its HEADER, not its body.

    Header-only is deliberate: fork choice and SPV (later modules) can verify
    and compare blocks by shipping just 80-byte headers, without downloading
    any transactions. The link between header and body is the merkle_root."""
    return double_sha256(serialize_header(b.header))


def hash_hex(b: Block) -> str:
    """Human-readable hash. NOTE: Bitcoin block explorers print the hash in
    REVERSED byte order (little-endian display quirk). We print natural order
    here — flagging it so you're not confused when your hash doesn't match a
    real explorer. (Reversing it is your extension task below.)"""
    return block_hash(b).hex()


# ---------------------------------------------------------------------------
# (2) STORAGE: whole block <-> JSON  (bytes are hex-encoded to survive JSON)
# ---------------------------------------------------------------------------
# The gotcha: json can't hold raw `bytes`. So every bytes field becomes a hex
# string on the way out and is decoded back on the way in. This is the "solve
# it yourself" part from the contract — here's one clean way.

def tx_to_dict(t: Transaction) -> dict:
    return {
        "id": t.id.hex(),
        "inputs": [
            {"txid": i.txid.hex(), "out_index": i.out_index,
             "signature": i.signature.hex(), "pub_key": i.pub_key.hex()}
            for i in t.inputs
        ],
        "outputs": [
            {"value": o.value, "pub_key_hash": o.pub_key_hash.hex()}
            for o in t.outputs
        ],
    }


def tx_from_dict(d: dict) -> Transaction:
    return Transaction(
        id=bytes.fromhex(d["id"]),
        inputs=[TxInput(bytes.fromhex(i["txid"]), i["out_index"],
                        bytes.fromhex(i["signature"]), bytes.fromhex(i["pub_key"]))
                for i in d["inputs"]],
        outputs=[TxOutput(o["value"], bytes.fromhex(o["pub_key_hash"]))
                 for o in d["outputs"]],
    )


def block_to_dict(b: Block) -> dict:
    """A block as a plain JSON-safe dict (bytes -> hex). Used for both disk
    storage and network messages."""
    return {
        "header": {
            "version": b.header.version,
            "prev_hash": b.header.prev_hash.hex(),
            "merkle_root": b.header.merkle_root.hex(),
            "timestamp": b.header.timestamp,
            "bits": b.header.bits,
            "nonce": b.header.nonce,
        },
        "height": b.height,
        "transactions": [tx_to_dict(t) for t in b.transactions],
    }


def block_from_dict(d: dict) -> Block:
    hd = d["header"]
    header = BlockHeader(
        version=hd["version"],
        prev_hash=bytes.fromhex(hd["prev_hash"]),
        merkle_root=bytes.fromhex(hd["merkle_root"]),
        timestamp=hd["timestamp"],
        bits=hd["bits"],
        nonce=hd["nonce"],
    )
    return Block(header=header, height=d["height"],
                 transactions=[tx_from_dict(t) for t in d["transactions"]])


def serialize_block(b: Block) -> bytes:
    """Whole block -> bytes for disk/wire. We do NOT hash this — identity is
    the header only."""
    return json.dumps(block_to_dict(b), sort_keys=True).encode()


def deserialize_block(data: bytes) -> Block:
    return block_from_dict(json.loads(data.decode()))
