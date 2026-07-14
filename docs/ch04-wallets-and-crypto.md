# Chapter 4 — Wallets & cryptography

## The idea

Until now coins were locked to fake strings — anyone could claim them. Real
ownership relies on **math you can't fake**, via two primitives:

- **A keypair** — a secret **private key** and a **public key** derived from it.
  Public-from-private is easy; the reverse is computationally impossible.
- **A digital signature** — `sign(private, msg)` produces a signature that
  `verify(public, msg, signature)` accepts. Only the private-key holder can make
  one; anyone can check it. Change the message by a byte and it fails.

"Spending a coin" = **signing** with your private key; "the network accepting it"
= **verifying** against the public key the coin was locked to. No trust, just math.

## The address pipeline

You don't share your raw public key — you share a hashed, checksummed, encoded
version called an **address**:

```
public key (33 bytes)
  → SHA-256 → RIPEMD-160        = 20-byte pubkey hash  (this goes in TxOutput!)
    → prepend version byte
      → append 4-byte checksum  (first 4 bytes of double-SHA256)
        → Base58 encode         = the address
```

## The code — `wallet.py`

Uses secp256k1 (Bitcoin's curve) via the `cryptography` library.

```python
import hashlib
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

VERSION = b"\x00"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"  # no 0 O I l

def _sha256(b): return hashlib.sha256(b).digest()

def public_key_hash(pub: bytes) -> bytes:          # HASH160 = RIPEMD160(SHA256(pub))
    ripe = hashlib.new("ripemd160"); ripe.update(_sha256(pub)); return ripe.digest()

def b58encode(b: bytes) -> str:
    n = int.from_bytes(b, "big"); out = ""
    while n > 0:
        n, r = divmod(n, 58); out = _B58[r] + out
    pad = len(b) - len(b.lstrip(b"\x00"))
    return "1" * pad + out

def b58check_encode(payload: bytes) -> str:
    checksum = _sha256(_sha256(payload))[:4]
    return b58encode(payload + checksum)

def address_from_pubkey(pub: bytes) -> str:
    return b58check_encode(VERSION + public_key_hash(pub))

def verify(pub, data, signature) -> bool:
    try:
        key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256K1(), pub)
        key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
        return True
    except Exception:
        return False

class Wallet:
    def __init__(self, private_key):
        self._priv = private_key
        self.public_key = private_key.public_key().public_bytes(
            serialization.Encoding.X962,
            serialization.PublicFormat.CompressedPoint)      # 33-byte compressed

    @classmethod
    def new(cls):
        return cls(ec.generate_private_key(ec.SECP256K1()))

    def public_key_hash(self): return public_key_hash(self.public_key)
    def address(self):         return address_from_pubkey(self.public_key)
    def sign(self, data):      return self._priv.sign(data, ec.ECDSA(hashes.SHA256()))
```

## Learner questions

**Q: What is `ripemd160`, and why hash twice (SHA-256 then RIPEMD-160)?**
RIPEMD-160 is another hash function whose output is **20 bytes** (shorter than
SHA-256's 32). Stacking two *different* hash families gives shorter addresses
*and* defense-in-depth (if one is ever weakened, the other still stands). Bitcoin
calls this combo **HASH160**.

**Q: Why the checksum, and why Base58?**
The **checksum** (4 bytes derived from the payload) is a spell-checker: when you
type an address, the software recomputes it and compares — a single mistyped
character won't match, so coins aren't sent into the void. It catches *typos*, not
attackers. **Base58** writes bytes as text using 58 characters — alphanumeric
minus the look-alikes `0 O I l` — so addresses are short and unambiguous to
copy by hand.

**Q: What is `b58check_encode` doing, intuitively?**
"Here's my data (version + pubkey hash), plus a 4-byte seal derived from it, all
written in human-friendly text. Change any character and the seal won't match."

**Q: What is `@classmethod`, and `cls`, in `new`?**
A normal method takes `self` (an instance). A `@classmethod` takes `cls` (the
class itself) and is called on the class: `Wallet.new()`. It's a **factory** — an
alternate constructor. `__init__` demands you already have a private key; `new`
generates one and calls `cls(...)` (which *is* `Wallet(...)`) to build a ready
wallet.

**Q: Why the version byte in an address?**
It's a **type/network tag** — like a country code. `0x00` → mainnet address
starting with `1`; `0x05` → script address starting with `3`; `0x6F` → testnet
starting with `m`/`n`. It makes address types visually and programmatically
distinguishable, and stops you sending mainnet coins to a testnet address (the
version won't match). You could give BlockCoin its own byte for a branded prefix.

**Q: How do I actually *test* code that's split across modules? Do I run
everything through `main.py`?**
No. The thing that trips people up is **relative imports** (`from .block import`):
they only work when Python treats the file as part of a package. So run modules
with `-m` and dots from the project root: `python -m minichain.wallet` (✅), not
`python minichain/wallet.py` (❌ — `attempted relative import`). Three ways to
test, cheap → proper: (1) a terminal one-liner `python -c "..."`; (2) an
`if __name__ == "__main__":` block in the module; (3) a real **test file** —
`tests/test_wallet.py` full of small `test_` functions that `assert` things, run
with `python -m tests.test_wallet`. Habit: one `tests/test_<module>.py` per
module, so changing code anywhere gives you instant feedback on what broke.

## Checkpoint

Generate a wallet; its address starts with `1` (the `0x00` version showing
through). Sign a message and confirm `verify` is `True` with the signer's key,
`False` with a different key, and `False` if the message is altered. Then the
**theft test**: build an input spending someone else's coin but signed with *your*
key — a perfectly valid signature — and confirm verification still rejects it,
because your pubkey doesn't hash to the lock. *A valid signature on someone else's
coin is worthless.*
