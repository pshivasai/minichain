"""
tests/test_utxo.py — tests for the UTXO model (balance + coin selection).

Run from the PROJECT ROOT:
    python3 -m tests.test_utxo

Uses an in-memory SQLite chain (":memory:") so every test starts fresh with
no file to clean up.
"""

from minichain import coin
from minichain.chain import Chain, build_next_block
from minichain.tx import new_coinbase
from minichain.utxo import balance, find_spendable_outputs
from minichain.wallet import Wallet


def _chain_paying(n_blocks: int, pub_key_hash: bytes) -> Chain:
    """Fresh in-memory chain with n_blocks mined, each rewarding pub_key_hash."""
    c = Chain.open(":memory:")
    for _ in range(n_blocks):
        h = c.get_block(c.last_hash()).height + 1
        cb = new_coinbase(pub_key_hash, coin.block_reward(h), h)
        c.add_block(build_next_block(c, [cb]))
    return c


def test_balance_equals_sum_of_rewards():
    w = Wallet.new()
    c = _chain_paying(2, w.public_key_hash())          # heights 1,2 -> 50 + 50
    assert balance(c, w.public_key_hash()) == 100 * coin.COIN


def test_find_spendable_gathers_enough():
    w = Wallet.new()
    c = _chain_paying(2, w.public_key_hash())          # owns 100 BLC
    total, outs = find_spendable_outputs(c, w.public_key_hash(), 70 * coin.COIN)
    assert total >= 70 * coin.COIN                     # gathered enough
    assert outs                                        # and pointed at real UTXOs
    assert all(idxs for idxs in outs.values())         # every entry has index(es)


def test_insufficient_funds_returns_less():
    w = Wallet.new()
    c = _chain_paying(1, w.public_key_hash())          # owns only 50 BLC
    total, _ = find_spendable_outputs(c, w.public_key_hash(), 999 * coin.COIN)
    assert total < 999 * coin.COIN                     # caller must reject this


def test_stranger_has_zero_balance():
    owner, stranger = Wallet.new(), Wallet.new()
    c = _chain_paying(3, owner.public_key_hash())
    assert balance(c, stranger.public_key_hash()) == 0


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
