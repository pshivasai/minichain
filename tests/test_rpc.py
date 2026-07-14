"""
tests/test_rpc.py — the JSON-RPC dispatch layer.

We test RpcServer.dispatch directly (the method logic); the HTTP wrapper around
it is trusted stdlib. Run from the PROJECT ROOT:
    python3 -m tests.test_rpc
"""

from minichain import coin
from minichain.chain import Chain
from minichain.mempool import Mempool
from minichain.rpc import RpcServer
from minichain.wallet import Wallet


def _server():
    return RpcServer(Chain.open(":memory:"), Mempool())


def test_getheight_starts_at_zero():
    s = _server()
    assert s.dispatch({"method": "getheight", "params": [], "id": 1}) == {"id": 1, "result": 0}


def test_mine_advances_height_and_pays_reward():
    s = _server()
    addr = Wallet.new().address()
    r = s.dispatch({"method": "mine", "params": [addr], "id": 1})
    assert r["result"]["height"] == 1
    bal = s.dispatch({"method": "getbalance", "params": [addr], "id": 2})
    assert bal["result"] == 50 * coin.COIN


def test_gettip_matches_getheight():
    s = _server()
    s.dispatch({"method": "mine", "params": [Wallet.new().address()], "id": 1})
    tip = s.dispatch({"method": "gettip", "params": [], "id": 2})["result"]
    height = s.dispatch({"method": "getheight", "params": [], "id": 3})["result"]
    assert tip["height"] == height


def test_unknown_method_returns_error():
    s = _server()
    r = s.dispatch({"method": "bogus", "params": [], "id": 9})
    assert "error" in r and "result" not in r


def test_bad_address_returns_error_not_crash():
    s = _server()
    r = s.dispatch({"method": "getbalance", "params": ["definitely not valid"], "id": 1})
    assert "error" in r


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
