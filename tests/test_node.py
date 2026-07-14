"""
tests/test_node.py — transaction gossip across peers.

Run from the PROJECT ROOT:
    python3 -m tests.test_node
"""

from minichain import coin
from minichain.chain import Chain, build_next_block
from minichain.node import Node
from minichain.tx import new_coinbase
from minichain.txbuild import new_transaction
from minichain.wallet import Wallet


def _funded_chain(wallet):
    c = Chain.open(":memory:")
    c.add_block(build_next_block(
        c, [new_coinbase(wallet.public_key_hash(), coin.block_reward(1), 1)]))
    return c


def test_tx_reaches_an_indirect_peer():
    alice, bob = Wallet.new(), Wallet.new()
    chain = _funded_chain(alice)
    A, B, C = Node("A", chain), Node("B", chain), Node("C", chain)
    A.connect(B); B.connect(C)                         # line: A - B - C
    A.submit_transaction(new_transaction(alice, bob.address(), 10 * coin.COIN, chain))
    assert len(A.mempool) == 1 and len(B.mempool) == 1 and len(C.mempool) == 1


def test_invalid_tx_does_not_spread():
    alice, bob = Wallet.new(), Wallet.new()
    chain = _funded_chain(alice)
    A, B = Node("A", chain), Node("B", chain)
    A.connect(B)
    A.submit_transaction(new_transaction(alice, bob.address(), 10 * coin.COIN, chain))
    # a second tx spending the same coin is a double-spend -> must not spread
    A.submit_transaction(new_transaction(alice, bob.address(), 5 * coin.COIN, chain))
    assert len(A.mempool) == 1 and len(B.mempool) == 1


def test_gossip_terminates_in_a_cycle():
    """A-B-C-A triangle. Without dedup this would relay forever; dedup stops it,
    and every node ends with exactly one copy."""
    alice, bob = Wallet.new(), Wallet.new()
    chain = _funded_chain(alice)
    A, B, C = Node("A", chain), Node("B", chain), Node("C", chain)
    A.connect(B); B.connect(C); C.connect(A)           # cycle
    A.submit_transaction(new_transaction(alice, bob.address(), 10 * coin.COIN, chain))
    assert len(A.mempool) == 1 and len(B.mempool) == 1 and len(C.mempool) == 1


def _three_nodes_line():
    """A - B - C, each with its OWN chain (identical hardcoded genesis)."""
    A = Node("A", Chain.open(":memory:"))
    B = Node("B", Chain.open(":memory:"))
    C = Node("C", Chain.open(":memory:"))
    A.connect(B); B.connect(C)
    return A, B, C


def test_block_propagates_and_all_agree():
    A, B, C = _three_nodes_line()
    A.mine(Wallet.new())                               # A mines, block gossips
    tips = [n.chain.last_hash() for n in (A, B, C)]
    heights = [n.chain.get_block(n.chain.last_hash()).height for n in (A, B, C)]
    assert heights == [1, 1, 1]                        # everyone advanced
    assert tips[0] == tips[1] == tips[2]               # to the SAME block


def test_mined_txs_leave_every_mempool():
    A, B, C = _three_nodes_line()
    alice, bob, miner = Wallet.new(), Wallet.new(), Wallet.new()
    A.mine(alice)                                      # fund Alice, propagate
    A.submit_transaction(new_transaction(alice, bob.address(), 10 * coin.COIN, A.chain))
    assert len(A.mempool) == len(B.mempool) == len(C.mempool) == 1   # gossiped
    A.mine(miner)                                      # mine it, propagate the block
    assert len(A.mempool) == len(B.mempool) == len(C.mempool) == 0   # cleared everywhere
    from minichain.utxo import balance
    assert balance(C.chain, bob.public_key_hash()) == 10 * coin.COIN  # C sees the payment


def test_fresh_node_syncs_to_tip():
    from minichain.utxo import balance
    alice = Wallet.new()
    A = Node("A", Chain.open(":memory:"))
    for _ in range(4):
        A.mine(alice)                                  # network at height 4

    D = Node("D", Chain.open(":memory:"))              # fresh, height 0
    assert D.height() == 0
    D.connect(A)
    D.sync_from(A)
    assert D.height() == 4                              # caught up
    assert D.chain.last_hash() == A.chain.last_hash()  # to the exact same tip
    assert balance(D.chain, alice.public_key_hash()) == 200 * coin.COIN  # state rebuilt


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
