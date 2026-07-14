"""
tests/test_reorg.py — fork choice: heaviest chain wins, ties keep first-seen.

Run from the PROJECT ROOT:
    python3 -m tests.test_reorg
"""

from minichain import coin
from minichain.block import Block, BlockHeader
from minichain.chain import Chain
from minichain.consensus import mine
from minichain.merkle import block_merkle_root
from minichain.serialize import block_hash
from minichain.tx import new_coinbase
from minichain.utxo import balance
from minichain.wallet import Wallet


def _mk(prev_hash, height, wallet):
    cb = new_coinbase(wallet.public_key_hash(), coin.block_reward(height), height)
    b = Block(BlockHeader(1, prev_hash, b"", 1_700_000_001, 0, 0), height, [cb])
    b.header.merkle_root = block_merkle_root(b)
    mine(b)
    return b


def test_tie_keeps_first_seen():
    c = Chain.open(":memory:")
    g = c.last_hash()
    a, b = Wallet.new(), Wallet.new()
    A1 = _mk(g, 1, a); c.add_block(A1)
    B1 = _mk(g, 1, b); c.add_block(B1)               # same height -> tie
    assert c.last_hash() == block_hash(A1)           # tip stays on the first one
    assert balance(c, a.public_key_hash()) == 50 * coin.COIN
    assert balance(c, b.public_key_hash()) == 0


def test_heavier_branch_triggers_reorg():
    c = Chain.open(":memory:")
    g = c.last_hash()
    a, b = Wallet.new(), Wallet.new()
    A1 = _mk(g, 1, a); c.add_block(A1)
    B1 = _mk(g, 1, b); c.add_block(B1)
    B2 = _mk(block_hash(B1), 2, b); c.add_block(B2)  # branch B pulls ahead
    assert c.last_hash() == block_hash(B2)           # reorged onto B
    assert balance(c, a.public_key_hash()) == 0      # A1 orphaned
    assert balance(c, b.public_key_hash()) == 100 * coin.COIN


def test_orphaned_tx_returns_to_mempool():
    from minichain.node import Node
    from minichain.txbuild import new_transaction
    N = Node("N", Chain.open(":memory:"))
    alice, bob, mA, mB = Wallet.new(), Wallet.new(), Wallet.new(), Wallet.new()

    N.mine(alice)                                    # block1: Alice funded
    block1 = N.chain.last_hash()
    tx = new_transaction(alice, bob.address(), 10 * coin.COIN, N.chain)
    N.submit_transaction(tx)
    N.mine(mA)                                       # branch A confirms the payment
    assert balance(N.chain, bob.public_key_hash()) == 10 * coin.COIN
    assert len(N.mempool) == 0

    # heavier competing branch that forks before the payment
    B2 = _mk(block1, 2, mB); N.receive_block(B2)
    B3 = _mk(block_hash(B2), 3, mB); N.receive_block(B3)   # reorg

    assert N.chain.last_hash() == block_hash(B3)     # switched to branch B
    assert balance(N.chain, bob.public_key_hash()) == 0   # payment orphaned
    assert tx.id in N.mempool.txs                    # ...and returned to the pool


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
