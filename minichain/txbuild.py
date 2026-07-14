"""
txbuild.py — Module 5 Part 2: build, sign, and verify a spend.

Spending a coin = proving two things about every input:
  Check A: the public key you reveal hashes to the pub_key_hash the coin was
           locked to.                          (right key for this lock)
  Check B: your signature over the tx digest verifies against that public key.
                                               (you hold the matching private key)

The digest signed commits to ALL inputs + ALL outputs, so nobody can grab your
signed tx and redirect the coins — any change breaks the signature.
"""

import hashlib

from .tx import Transaction, TxInput, TxOutput
from .utxo import find_spendable_outputs
from .wallet import b58decode, public_key_hash, verify


def pubkeyhash_from_address(addr: str) -> bytes:
    """Undo the address pipeline: strip the version byte and 4-byte checksum,
    leaving the 20-byte pub_key_hash in the middle."""
    raw = b58decode(addr)
    return raw[1:-4]


def find_transaction(chain, txid: bytes) -> Transaction | None:
    """Locate a transaction anywhere in the chain by its id."""
    for block in chain.iter_blocks():
        for tx in block.transactions:
            if tx.id == txid:
                return tx
    return None


def _prev_pkhs(chain, tx: Transaction) -> list[bytes]:
    """For each input, the pub_key_hash of the output it is trying to spend."""
    out = []
    for inp in tx.inputs:
        prev = find_transaction(chain, inp.txid)
        out.append(prev.outputs[inp.out_index].pub_key_hash)
    return out


def _signing_digest(tx: Transaction, prev_pkhs: list[bytes]) -> bytes:
    """The bytes every input signs: commits to all input refs, the lock each
    input spends, and all outputs."""
    h = hashlib.sha256()
    for inp, pkh in zip(tx.inputs, prev_pkhs):
        h.update(inp.txid)
        h.update(inp.out_index.to_bytes(4, "big", signed=True))
        h.update(pkh)
    for o in tx.outputs:
        h.update(o.value.to_bytes(8, "big"))
        h.update(o.pub_key_hash)
    return hashlib.sha256(h.digest()).digest()


def new_transaction(from_wallet, to_address: str, amount: int, chain, fee: int = 0) -> Transaction:
    """Build + sign a payment of `amount` blox from `from_wallet` to `to_address`.
    `fee` is left unspent (not returned as change) for the miner to collect."""
    pkh = from_wallet.public_key_hash()
    need = amount + fee
    total, spendable = find_spendable_outputs(chain, pkh, need)
    if total < need:
        raise ValueError(f"insufficient funds: have {total}, need {need}")

    # inputs: one per output we're consuming, tagged with our public key
    inputs = []
    for txid, indexes in spendable.items():
        for idx in indexes:
            inputs.append(TxInput(txid=txid, out_index=idx,
                                  pub_key=from_wallet.public_key))

    # outputs: the payment, plus change back to ourselves. The gap between
    # inputs and outputs (i.e. total - amount - change == fee) goes to the miner.
    outputs = [TxOutput(value=amount, pub_key_hash=pubkeyhash_from_address(to_address))]
    change = total - amount - fee
    if change > 0:
        outputs.append(TxOutput(value=change, pub_key_hash=pkh))

    tx = Transaction(inputs=inputs, outputs=outputs)

    # sign: every input signs the same digest over the whole tx
    digest = _signing_digest(tx, _prev_pkhs(chain, tx))
    for inp in tx.inputs:
        inp.signature = from_wallet.sign(digest)

    tx.id = tx.hash()
    return tx


def verify_transaction(tx: Transaction, chain) -> bool:
    """Run Check A + Check B on every input. Coinbase mints, so it's exempt."""
    if tx.is_coinbase():
        return True
    prev_pkhs = _prev_pkhs(chain, tx)
    digest = _signing_digest(tx, prev_pkhs)
    for inp, locked_pkh in zip(tx.inputs, prev_pkhs):
        if public_key_hash(inp.pub_key) != locked_pkh:   # Check A: right key?
            return False
        if not verify(inp.pub_key, digest, inp.signature):  # Check B: right owner?
            return False
    return True


def transaction_fee(tx: Transaction, chain) -> int:
    """Fee = (sum of the values this tx spends) - (sum of the values it creates).
    Coinbase mints new coins, so it has no fee."""
    if tx.is_coinbase():
        return 0
    in_sum = 0
    for inp in tx.inputs:
        prev = find_transaction(chain, inp.txid)
        in_sum += prev.outputs[inp.out_index].value
    out_sum = sum(o.value for o in tx.outputs)
    return in_sum - out_sum
