"""
tests/test_account.py — the account model (transfers, nonce, signatures).

Run from the PROJECT ROOT:
    python3 -m tests.test_account
"""

from minichain.account import AccountState, make_transfer
from minichain.wallet import Wallet


def _funded(amount=100):
    alice, bob = Wallet.new(), Wallet.new()
    state = AccountState()
    state.credit(alice.public_key_hash(), amount)
    return state, alice, bob


def test_transfer_moves_balance():
    state, alice, bob = _funded()
    state.apply(make_transfer(alice, bob.public_key_hash(), 30, nonce=0))
    assert state.balance(alice.public_key_hash()) == 70
    assert state.balance(bob.public_key_hash()) == 30


def test_replay_is_rejected_by_nonce():
    state, alice, bob = _funded()
    tx = make_transfer(alice, bob.public_key_hash(), 30, nonce=0)
    state.apply(tx)
    try:
        state.apply(tx)                       # exact same signed tx again
        assert False, "replay should be rejected"
    except ValueError:
        pass


def test_wrong_nonce_is_rejected():
    state, alice, bob = _funded()
    try:
        state.apply(make_transfer(alice, bob.public_key_hash(), 10, nonce=7))
        assert False
    except ValueError:
        pass


def test_insufficient_funds_is_rejected():
    state, alice, bob = _funded(amount=5)
    try:
        state.apply(make_transfer(alice, bob.public_key_hash(), 10, nonce=0))
        assert False
    except ValueError:
        pass


def test_tampered_amount_fails_signature():
    state, alice, bob = _funded()
    tx = make_transfer(alice, bob.public_key_hash(), 10, nonce=0)
    tx.amount = 90                            # edit after signing
    try:
        state.apply(tx)
        assert False
    except ValueError:
        pass


def test_state_root_changes_on_transfer():
    state, alice, bob = _funded()
    before = state.state_root()
    state.apply(make_transfer(alice, bob.public_key_hash(), 1, nonce=0))
    assert state.state_root() != before


if __name__ == "__main__":
    import sys
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    passed = 0
    for fn in tests:
        try:
            fn(); print(f"PASS  {fn.__name__}"); passed += 1
        except AssertionError:
            print(f"FAIL  {fn.__name__}")
        except Exception as e:
            print(f"ERROR {fn.__name__}: {type(e).__name__}: {e}")
    print(f"\n{passed}/{len(tests)} passed")
    sys.exit(0 if passed == len(tests) else 1)
