"""
wallet.py — Module 4: keys, signatures, addresses.

A wallet is just a keypair on the secp256k1 curve (Bitcoin's curve):
  - private key: your secret. Signs. Never leaves your machine.
  - public key : derived from private. Shared. Verifies your signatures.
  - address    : a hashed + checksummed + Base58-encoded public key. What you
                 hand to someone so they can pay you.

Ownership of a coin = ability to produce a signature that verifies against the
public key the coin was locked to. That's it. No trust, just math.
"""

import hashlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

VERSION = b"\x00"   # address version byte (Bitcoin mainnet uses 0x00)

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"  # no 0 O I l , cause htey look similar


# --- hashing helpers ------------------------------------------------------

def _sha256(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def public_key_hash(pub: bytes) -> bytes:
    """RIPEMD160(SHA256(pubkey)) -> the 20-byte hash stored in a TxOutput.
    Shorter than the pubkey, and hides the pubkey until you actually spend."""
    ripe = hashlib.new("ripemd160")
    ripe.update(_sha256(pub))
    return ripe.digest()


# --- Base58Check (address encoding) ---------------------------------------

def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    pad = len(b) - len(b.lstrip(b"\x00"))   # each leading zero byte -> '1'
    return "1" * pad + out


def b58check_encode(payload: bytes) -> str:
    """Append a 4-byte checksum, then Base58. The checksum is what makes a
    mistyped address get rejected instead of losing coins."""
    checksum = _sha256(_sha256(payload))[:4]
    return b58encode(payload + checksum)


def address_from_pubkey(pub: bytes) -> str:
    """Full pipeline: pubkey -> pubkey hash -> version+hash -> Base58Check."""
    return b58check_encode(VERSION + public_key_hash(pub))


# --- signing / verifying --------------------------------------------------

def verify(pub: bytes, data: bytes, signature: bytes) -> bool:
    """Does `signature` prove the holder of `pub`'s private key signed `data`?
    Anyone can call this with only the public key."""
    try:
        key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub)
        key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
        return True
    except (InvalidSignature, ValueError):
        return False
    
def b58decode(addr: str) -> bytes:
    out = 0

    for ch in addr:
        value = _B58.index(ch)
        out = out * 58 + value

    length = (out.bit_length() + 7) // 8
    decoded = out.to_bytes(length, "big")

    pad = len(addr) - len(addr.lstrip("1"))
    return b"\x00" * pad + decoded
    

def is_valid_address(addr: str) -> bool:
    # 1. Base58-decode addr back to bytes  (you need to write b58decode)
    # 2. split into payload = everything but last 4 bytes, and checksum = last 4
    # 3. recompute sha256(sha256(payload))[:4] and confirm it equals checksum
    # return True only if they match
    addr_bytes = b58decode(addr)
    payload = addr_bytes[:-4]
    a_checksum = addr_bytes[-4:]
    e_checksum = _sha256(_sha256(payload))[:4]
    if(a_checksum == e_checksum):
        return True
    return False



# --- the wallet -----------------------------------------------------------

class Wallet:
    def __init__(self, private_key: ec.EllipticCurvePrivateKey):
        self._priv = private_key
        self.public_key = private_key.public_key().public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.CompressedPoint,   # 33-byte compressed point
        )

    @classmethod
    def new(cls) -> "Wallet":
        return cls(ec.generate_private_key(ec.SECP256K1()))

    def public_key_hash(self) -> bytes:
        return public_key_hash(self.public_key)

    def address(self) -> str:
        return address_from_pubkey(self.public_key)

    def sign(self, data: bytes) -> bytes:
        """Prove ownership by signing `data` with the private key."""
        return self._priv.sign(data, ec.ECDSA(hashes.SHA256()))

    # --- persistence (a real wallet must survive between runs) ------------

    def save(self, path: str) -> None:
        """Write the private key to disk as PEM. Guard this file — it IS the
        money; anyone who reads it can spend your coins."""
        pem = self._priv.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        with open(path, "wb") as f:
            f.write(pem)

    @classmethod
    def load(cls, path: str) -> "Wallet":
        with open(path, "rb") as f:
            return cls(serialization.load_pem_private_key(f.read(), password=None))

