"""
validate.py — Module 6 Part B: full block validation.

A block is valid only if it passes EVERY rule below. This is what finally makes
`add_block` reject bad blocks instead of trusting whatever it's handed — closing
the "adds unconditionally" gap from the tensor reference.

Rules (each is one of the defenses you derived):
  1. proof of work is valid            (Module 3)
  2. every tx id matches its content   (Rule 1 — no edited body with a stale id)
  3. header merkle root matches txs    (Rule 2 — no edited body with a fixed id)
  4. exactly one coinbase, and it's first
  5. coinbase doesn't mint more than the allowed reward
  6. every non-coinbase tx passes Check A + Check B (Module 5)
"""

from . import coin
from .consensus import is_valid_pow
from .merkle import block_merkle_root
from .txbuild import transaction_fee, verify_transaction


def validate_block(chain, block) -> bool:
    # 1. proof of work — genesis (height 0) is not mined, so skip it there
    if block.height > 0 and not is_valid_pow(block):
        return False

    # 2. every transaction's stored id must equal its recomputed hash
    for tx in block.transactions:
        if tx.id != tx.hash():
            return False

    # 3. the header's merkle root must commit to exactly these transactions
    if block_merkle_root(block) != block.header.merkle_root:
        return False

    # 4. exactly one coinbase, and it must be the first transaction
    coinbases = [t for t in block.transactions if t.is_coinbase()]
    if len(coinbases) != 1 or not block.transactions[0].is_coinbase():
        return False

    # 5. no over-minting: coinbase output <= block reward + the fees it collects
    total_fees = sum(transaction_fee(t, chain)
                     for t in block.transactions if not t.is_coinbase())
    minted = sum(o.value for o in block.transactions[0].outputs)
    if minted > coin.block_reward(block.height) + total_fees:
        return False

    # 6. every real spend must satisfy Check A (right key) + Check B (valid sig)
    for tx in block.transactions:
        if not tx.is_coinbase() and not verify_transaction(tx, chain):
            return False

    return True
