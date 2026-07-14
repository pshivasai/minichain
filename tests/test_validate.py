"""
tests/test_validate.py — full block validation.

Run from the PROJECT ROOT:
    python3 -m tests.test_validate
"""

from minichain import coin
from minichain.chain import Chain, build_next_block
from minichain.tx import new_coinbase
from minichain.txbuild import new_transaction
from minichain.validate import validate_block
from minichain.wallet import Wallet


def _fund(wallet) -> Chain:
    """Fresh chain where `wallet` mined block 1 (owns 50 BLC)."""
    c = Chain.open(":memory:")
    c.add_block(build_next_block(
        c, [new_coinbase(wallet.public_key_hash(), coin.block_reward(1), 1)]))
    return c


def _next_height(c):
    return c.get_block(c.last_hash()).height + 1


def test_honest_block_is_valid():
    alice, bob, miner = Wallet.new(), Wallet.new(), Wallet.new()
    c = _fund(alice)
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, c)
    h = _next_height(c)
    block = build_next_block(c, [new_coinbase(miner.public_key_hash(), coin.block_reward(h), h), tx])
    assert validate_block(c, block) is True


def test_bad_pow_is_rejected():
    miner = Wallet.new()
    c = _fund(miner)
    h = _next_height(c)
    block = build_next_block(c, [new_coinbase(miner.public_key_hash(), coin.block_reward(h), h)])
    block.header.nonce += 1                       # break the proof of work
    assert validate_block(c, block) is False


def test_over_minting_is_rejected():
    miner = Wallet.new()
    c = _fund(miner)
    h = _next_height(c)
    greedy = new_coinbase(miner.public_key_hash(), 999 * coin.COIN, h)   # too much!
    block = build_next_block(c, [greedy])
    assert validate_block(c, block) is False


def test_tampered_tx_is_rejected():
    alice, bob, miner = Wallet.new(), Wallet.new(), Wallet.new()
    c = _fund(alice)
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, c)
    h = _next_height(c)
    block = build_next_block(c, [new_coinbase(miner.public_key_hash(), coin.block_reward(h), h), tx])
    block.transactions[1].outputs[0].value = 999 * coin.COIN            # edit after signing
    assert validate_block(c, block) is False


def test_add_block_raises_on_bad_block():
    miner = Wallet.new()
    c = _fund(miner)
    h = _next_height(c)
    block = build_next_block(c, [new_coinbase(miner.public_key_hash(), coin.block_reward(h), h)])
    block.header.nonce += 1
    try:
        c.add_block(block)
        assert False, "add_block should have rejected a bad block"
    except ValueError:
        pass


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
