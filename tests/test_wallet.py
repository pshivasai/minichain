"""
tests/test_wallet.py — a real test file for the wallet module.

Run it from the PROJECT ROOT with:
    python3 -m tests.test_wallet

Each `test_*` function checks one fact and `assert`s it. An assert that fails
raises AssertionError; the runner at the bottom catches it and reports FAIL
instead of crashing the whole file. (If you later `pip install pytest`, running
`pytest` will auto-discover these same functions — no __main__ block needed.)
"""

from minichain.wallet import Wallet, is_valid_address, verify


def test_generated_address_is_valid():
    w = Wallet.new()
    assert is_valid_address(w.address())


def test_address_with_a_typo_is_rejected():
    a = Wallet.new().address()
    bad = a[:-1] + ("A" if a[-1] != "A" else "B")   # corrupt the last char
    assert not is_valid_address(bad)


def test_pubkey_hash_is_20_bytes():
    assert len(Wallet.new().public_key_hash()) == 20


def test_signature_verifies_with_the_signers_key():
    w = Wallet.new()
    msg = b"Alice pays Bob 10 BLC"
    assert verify(w.public_key, msg, w.sign(msg))


def test_signature_fails_with_a_different_key():
    alice, bob = Wallet.new(), Wallet.new()
    msg = b"Alice pays Bob 10 BLC"
    assert not verify(bob.public_key, msg, alice.sign(msg))


def test_signature_fails_if_message_changed():
    w = Wallet.new()
    sig = w.sign(b"pay 10 BLC")
    assert not verify(w.public_key, b"pay 9999 BLC", sig)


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
