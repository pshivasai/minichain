"""
tests/test_txbuild.py — building, signing, and verifying spends.

Run from the PROJECT ROOT:
    python3 -m tests.test_txbuild
"""

from minichain import coin
from minichain.chain import Chain, build_next_block
from minichain.tx import Transaction, TxInput, TxOutput, new_coinbase
from minichain.txbuild import (
    _prev_pkhs, _signing_digest, new_transaction, verify_transaction,
)
from minichain.utxo import balance
from minichain.wallet import Wallet


def _fund(wallet) -> Chain:
    """Fresh chain where `wallet` has mined block 1 (owns 50 BLC)."""
    c = Chain.open(":memory:")
    c.add_block(build_next_block(
        c, [new_coinbase(wallet.public_key_hash(), coin.block_reward(1), 1)]))
    return c


def test_payment_moves_balance():
    alice, bob, miner = Wallet.new(), Wallet.new(), Wallet.new()
    c = _fund(alice)                                        # Alice: 50
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, c)
    c.add_block(build_next_block(
        c, [new_coinbase(miner.public_key_hash(), coin.block_reward(2), 2), tx]))
    assert balance(c, bob.public_key_hash()) == 10 * coin.COIN
    assert balance(c, alice.public_key_hash()) == 40 * coin.COIN   # change


def test_valid_tx_verifies():
    alice, bob = Wallet.new(), Wallet.new()
    c = _fund(alice)
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, c)
    assert verify_transaction(tx, c) is True


def test_tampered_output_is_rejected():
    alice, bob = Wallet.new(), Wallet.new()
    c = _fund(alice)
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, c)
    tx.outputs[0].value = 999 * coin.COIN                  # edit AFTER signing
    assert verify_transaction(tx, c) is False              # Check B catches it


def test_insufficient_funds_raises():
    alice, bob = Wallet.new(), Wallet.new()
    c = _fund(alice)                                        # only 50 BLC
    try:
        new_transaction(alice, bob.address(), 999 * coin.COIN, c)
        assert False, "should have raised"
    except ValueError:
        pass


def test_theft_is_rejected():
    """Bob tries to spend ALICE's coinbase output with his own key. Check A
    (pubkey must hash to the locked pkh) must reject it."""
    alice, bob = Wallet.new(), Wallet.new()
    c = _fund(alice)
    alice_coinbase = c.get_block(c.last_hash()).transactions[0]

    theft = Transaction(
        inputs=[TxInput(txid=alice_coinbase.id, out_index=0,
                        pub_key=bob.public_key)],           # Bob's key, Alice's coin
        outputs=[TxOutput(50 * coin.COIN, bob.public_key_hash())],
    )
    digest = _signing_digest(theft, _prev_pkhs(c, theft))
    theft.inputs[0].signature = bob.sign(digest)            # a perfectly valid Bob signature
    theft.id = theft.hash()

    assert verify_transaction(theft, c) is False            # rejected by Check A


if __name__ == "__main__":
    import sys
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    passed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS  {fn.__name__}")
            passed += 1
        except AssertionError:
            print(f"FAIL  {fn.__name__}")
        except Exception as e:
            print(f"ERROR {fn.__name__}: {type(e).__name__}: {e}")
    print(f"\n{passed}/{len(tests)} passed")
    sys.exit(0 if passed == len(tests) else 1)
