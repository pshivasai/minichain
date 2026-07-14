"""
account.py — Module 12: the ACCOUNT model (Ethereum-style), built beside the
UTXO chain for contrast.

UTXO (tx.py/utxo.py): state is a set of unspent outputs; a balance is computed by
scanning. ACCOUNT (here): state is a map address -> {balance, nonce}; a balance
is stored and read directly. A transfer just moves numbers between two entries.

An account's `nonce` is a per-account counter that gives replay protection +
ordering — the thing UTXO gets for free (a spent output can't be respent).

We key accounts by the same 20-byte pubkey hash the wallet already produces, and
reuse the wallet's ECDSA signing.
"""

import hashlib
from dataclasses import dataclass

from .wallet import public_key_hash, verify


@dataclass
class AccountTx:
    """A transfer: sender proves identity with their pubkey + signature."""
    sender_pubkey: bytes    # 33-byte pubkey (identifies AND verifies the sender)
    to: bytes               # recipient's 20-byte account id (a pubkey hash)
    amount: int
    nonce: int
    signature: bytes = b""

    def signing_bytes(self) -> bytes:
        """What the sender signs — everything EXCEPT the signature itself."""
        h = hashlib.sha256()
        h.update(self.sender_pubkey)
        h.update(self.to)
        h.update(self.amount.to_bytes(8, "big"))
        h.update(self.nonce.to_bytes(8, "big"))
        return h.digest()


class AccountState:
    """The whole world state: a map of account id -> {balance, nonce}."""

    def __init__(self):
        self.accounts: dict[bytes, dict] = {}

    def _acct(self, addr: bytes) -> dict:
        return self.accounts.setdefault(addr, {"balance": 0, "nonce": 0})

    def balance(self, addr: bytes) -> int:
        return self.accounts.get(addr, {"balance": 0})["balance"]   # read, not scan

    def credit(self, addr: bytes, amount: int) -> None:
        """Mint coins into an account (genesis / block reward)."""
        self._acct(addr)["balance"] += amount

    def apply(self, tx: AccountTx) -> None:
        """Validate and apply a transfer, mutating two accounts + the nonce."""
        sender = public_key_hash(tx.sender_pubkey)
        acct = self._acct(sender)

        if not verify(tx.sender_pubkey, tx.signing_bytes(), tx.signature):
            raise ValueError("bad signature")
        if tx.nonce != acct["nonce"]:                      # replay protection + ordering
            raise ValueError(f"bad nonce: expected {acct['nonce']}, got {tx.nonce}")
        if acct["balance"] < tx.amount:
            raise ValueError("insufficient funds")

        acct["balance"] -= tx.amount                       # the whole "spend": two edits
        self._acct(tx.to)["balance"] += tx.amount
        acct["nonce"] += 1

    def state_root(self) -> bytes:
        """One hash committing to the ENTIRE account map. Ethereum puts an
        equivalent (a Merkle-Patricia-trie root) in every block header — and
        it's what rollups commit to (Module 13)."""
        h = hashlib.sha256()
        for addr in sorted(self.accounts):
            a = self.accounts[addr]
            h.update(addr)
            h.update(a["balance"].to_bytes(16, "big"))
            h.update(a["nonce"].to_bytes(8, "big"))
        return h.digest()


def make_transfer(from_wallet, to_addr: bytes, amount: int, nonce: int) -> AccountTx:
    """Build + sign a transfer from a wallet (reuses secp256k1 signing)."""
    tx = AccountTx(from_wallet.public_key, to_addr, amount, nonce)
    tx.signature = from_wallet.sign(tx.signing_bytes())
    return tx
