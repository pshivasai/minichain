"""
rpc.py — Module 11: the node's public control panel (JSON-RPC over HTTP).

P2P is node <-> node. RPC is application -> node: a wallet, explorer, or exchange
asks one node questions and gives it commands, without being a full node itself.

Wire format (JSON-RPC): a client POSTs
    {"method": "getbalance", "params": ["1E49..."], "id": 1}
and gets back
    {"result": 5000000000, "id": 1}         (or {"error": "...", "id": 1})

Run it:  python -m minichain.rpc 8332 [db_path]
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

from .chain import Chain
from .mempool import Mempool, mine_block
from .serialize import block_to_dict, hash_hex, tx_from_dict
from .txbuild import pubkeyhash_from_address
from .utxo import balance
from .wallet import is_valid_address


class _Payee:
    """A stand-in 'miner' for mine_block, which only needs public_key_hash()."""
    def __init__(self, pkh: bytes):
        self._pkh = pkh

    def public_key_hash(self) -> bytes:
        return self._pkh


class RpcServer:
    """Holds the node state and maps method names to Python functions."""

    def __init__(self, chain: Chain, mempool: Mempool):
        self.chain = chain
        self.mempool = mempool
        self.methods = {
            "getheight": self.getheight,
            "gettip": self.gettip,
            "getbalance": self.getbalance,
            "getblock": self.getblock,
            "sendtransaction": self.sendtransaction,
            "mine": self.mine,
        }

    # --- methods (each is one RPC the client can call) --------------------

    def getheight(self):
        return self.chain.get_block(self.chain.last_hash()).height

    def gettip(self):
        tip = self.chain.get_block(self.chain.last_hash())
        return {"height": tip.height, "hash": hash_hex(tip)}

    def getbalance(self, address):
        if not is_valid_address(address):
            raise ValueError("invalid address")
        return balance(self.chain, pubkeyhash_from_address(address))   # in blox

    def getblock(self, block_hash_hex):
        block = self.chain.get_block(bytes.fromhex(block_hash_hex))
        if block is None:
            raise ValueError("block not found")
        return block_to_dict(block)

    def sendtransaction(self, tx_dict):
        """Submit an already-signed transaction (as its dict form) to the pool."""
        tx = tx_from_dict(tx_dict)
        accepted = self.mempool.add(tx, self.chain)
        return {"accepted": accepted, "txid": tx.id.hex()}

    def mine(self, address):
        if not is_valid_address(address):
            raise ValueError("invalid address")
        block = mine_block(self.chain, self.mempool,
                           _Payee(pubkeyhash_from_address(address)))
        return {"height": block.height, "hash": hash_hex(block)}

    # --- dispatch: turn a JSON-RPC request into a response ----------------

    def dispatch(self, request: dict) -> dict:
        rid = request.get("id")
        fn = self.methods.get(request.get("method"))
        if fn is None:
            return {"id": rid, "error": f"unknown method: {request.get('method')}"}
        params = request.get("params", [])
        try:
            result = fn(*params) if isinstance(params, list) else fn(**params)
            return {"id": rid, "result": result}
        except Exception as e:                       # any method error -> JSON error
            return {"id": rid, "error": str(e)}


def _make_handler(rpc: RpcServer):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            try:
                request = json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return self._reply({"error": "invalid JSON"})
            self._reply(rpc.dispatch(request))

        def _reply(self, obj):
            data = json.dumps(obj).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):                # silence per-request logging
            pass

    return Handler


def serve(host="127.0.0.1", port=8332, db_path="blockchain.db"):
    rpc = RpcServer(Chain.open(db_path), Mempool())
    httpd = HTTPServer((host, port), _make_handler(rpc))
    print(f"RPC on http://{host}:{port}  methods: {', '.join(rpc.methods)}")
    httpd.serve_forever()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8332
    db = sys.argv[2] if len(sys.argv) > 2 else "blockchain.db"
    serve(port=port, db_path=db)
