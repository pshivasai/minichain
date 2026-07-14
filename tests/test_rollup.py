"""
tests/test_rollup.py — a toy rollup: honest batches verify, fraud is caught.

Run from the PROJECT ROOT:
    python3 -m tests.test_rollup
"""

from minichain.account import make_transfer
from minichain.rollup import Sequencer, verify_batches
from minichain.wallet import Wallet


def _setup():
    alice, bob, carol = Wallet.new(), Wallet.new(), Wallet.new()
    alloc = {alice.public_key_hash(): 100}
    return alloc, alice, bob, carol


def test_honest_batches_verify():
    alloc, alice, bob, carol = _setup()
    seq = Sequencer(alloc)
    b1 = seq.submit_batch([make_transfer(alice, bob.public_key_hash(), 30, 0),
                           make_transfer(alice, carol.public_key_hash(), 20, 1)])
    b2 = seq.submit_batch([make_transfer(bob, carol.public_key_hash(), 10, 0)])
    assert verify_batches(alloc, [b1, b2]) is True
    assert seq.state.balance(carol.public_key_hash()) == 30


def test_tampered_root_is_rejected():
    alloc, alice, bob, _ = _setup()
    seq = Sequencer(alloc)
    b1 = seq.submit_batch([make_transfer(alice, bob.public_key_hash(), 30, 0)])
    b1.new_root = b"\x11" * 32                       # sequencer lies about the result
    assert verify_batches(alloc, [b1]) is False


def test_invalid_tx_in_batch_is_rejected():
    alloc, alice, bob, _ = _setup()
    seq = Sequencer(alloc)
    # overspend: Alice only has 100. Build the batch by hand so the bad tx is included.
    from minichain.rollup import Batch
    from minichain.account import AccountState
    prev = AccountState(); prev.credit(alice.public_key_hash(), 100)
    prev_root = prev.state_root()
    bad = make_transfer(alice, bob.public_key_hash(), 999, 0)
    batch = Batch(prev_root, b"\x00" * 32, [bad])
    assert verify_batches(alloc, [batch]) is False


def test_batch_must_chain_onto_previous():
    alloc, alice, bob, _ = _setup()
    seq = Sequencer(alloc)
    b1 = seq.submit_batch([make_transfer(alice, bob.public_key_hash(), 30, 0)])
    b1.prev_root = b"\x22" * 32                      # doesn't chain onto genesis
    assert verify_batches(alloc, [b1]) is False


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
