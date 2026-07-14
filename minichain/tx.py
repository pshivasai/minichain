"""
tx.py — transactions in the UTXO model.

A transaction spends previous outputs (inputs) and creates new ones (outputs).
There are no account balances anywhere; a wallet's balance is just the sum of
the unspent outputs it can unlock. This mirrors Bitcoin exactly.

Design decision (carried from the handoff):
  TxOutput carries its lock as a *field* (pub_key_hash for now), NOT hardcoded
  unlock logic. When we build the Script engine (Module 9) it slots in as a new
  field (script_pubkey) beside this one — an addition, not a rewrite.
"""

import hashlib
from dataclasses import dataclass, field


@dataclass
class TxOutput:
    """A spendable coin: an amount, locked to whoever can satisfy the lock."""
    value: int          # amount in blox (see coin.py) — always an integer
    pub_key_hash: bytes  # simple lock: hash of the recipient's public key
    # script_pubkey: bytes = b""   # <-- seam for the real Script engine later


@dataclass
class TxInput:
    """A reference to a previous output being spent, plus proof to unlock it."""
    txid: bytes        # id of the tx holding the output we're spending
    out_index: int     # which output of that tx (index into its Outputs)
    signature: bytes = b""   # proof the spender owns it (filled in Module 4)
    pub_key: bytes = b""     # spender's public key


@dataclass
class Transaction:
    """A set of inputs consumed and outputs created. `id` is its hash."""
    id: bytes = b""
    inputs: list[TxInput] = field(default_factory=list)
    outputs: list[TxOutput] = field(default_factory=list)

    def is_coinbase(self) -> bool:
        """A coinbase tx mints new coins: it has one input that references no
        real previous output (empty txid, out_index == -1)."""
        return (
            len(self.inputs) == 1
            and len(self.inputs[0].txid) == 0
            and self.inputs[0].out_index == -1
        )

    def hash(self) -> bytes:
        """The transaction's identity = double-SHA256 of its contents.

        We hash txid + out_index + pub_key of each input, and value +
        pub_key_hash of each output. We deliberately EXCLUDE `signature` so the
        id is stable before/after signing (avoids 'transaction malleability')."""
        h = hashlib.sha256()
        for i in self.inputs:
            h.update(i.txid)
            h.update(i.out_index.to_bytes(4, "big", signed=True))
            h.update(i.pub_key)
        for o in self.outputs:
            h.update(o.value.to_bytes(8, "big"))
            h.update(o.pub_key_hash)
        return hashlib.sha256(h.digest()).digest()


def new_coinbase(pub_key_hash: bytes, reward: int, height: int) -> Transaction:
    """The block reward tx: mints `reward` blox to `pub_key_hash` out of thin
    air. The block `height` is baked into the input so every coinbase has a
    unique id (Bitcoin does this too — see BIP34)."""
    tx = Transaction(
        inputs=[TxInput(txid=b"", out_index=-1, pub_key=b"coinbase:%d" % height)],
        outputs=[TxOutput(value=reward, pub_key_hash=pub_key_hash)],
    )
    tx.id = tx.hash()
    return tx
