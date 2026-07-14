"""
tests/test_mempool.py — the pending pool and the mining loop.

Run from the PROJECT ROOT:
    python3 -m tests.test_mempool
"""

from minichain import coin
from minichain.chain import Chain, build_next_block
from minichain.mempool import Mempool, mine_block
from minichain.tx import new_coinbase
from minichain.txbuild import new_transaction
from minichain.utxo import balance
from minichain.wallet import Wallet


def _fund(wallet) -> Chain:
    c = Chain.open(":memory:")
    c.add_block(build_next_block(
        c, [new_coinbase(wallet.public_key_hash(), coin.block_reward(1), 1)]))
    return c


def test_valid_tx_enters_pool():
    alice, bob = Wallet.new(), Wallet.new()
    c = _fund(alice)
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, c)
    mp = Mempool()
    assert mp.add(tx, c) is True
    assert len(mp) == 1


def test_coinbase_is_rejected():
    c = _fund(Wallet.new())
    mp = Mempool()
    assert mp.add(new_coinbase(b"x" * 20, coin.block_reward(9), 9), c) is False


def test_double_spend_is_rejected():
    alice, bob, carol = Wallet.new(), Wallet.new(), Wallet.new()
    c = _fund(alice)
    mp = Mempool()
    assert mp.add(new_transaction(alice, bob.address(), 10 * coin.COIN, c), c) is True
    # a second tx spending Alice's same (only) UTXO must be refused
    assert mp.add(new_transaction(alice, carol.address(), 5 * coin.COIN, c), c) is False
    assert len(mp) == 1


def test_mine_pays_reward_plus_fees_and_empties_pool():
    alice, bob, miner = Wallet.new(), Wallet.new(), Wallet.new()
    c = _fund(alice)
    mp = Mempool()
    mp.add(new_transaction(alice, bob.address(), 10 * coin.COIN, c, fee=1 * coin.COIN), c)

    h = c.get_block(c.last_hash()).height + 1
    mine_block(c, mp, miner)

    assert len(mp) == 0                                             # pool drained
    assert balance(c, bob.public_key_hash()) == 10 * coin.COIN      # Bob paid
    assert balance(c, alice.public_key_hash()) == 39 * coin.COIN    # 50 - 10 - 1
    assert balance(c, miner.public_key_hash()) == coin.block_reward(h) + 1 * coin.COIN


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
