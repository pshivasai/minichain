# RPC / API — the node's public control panel

## The idea

You built **P2P** (node ↔ node gossip). RPC is a different audience:
**application → one node.** A wallet, block explorer, or exchange asks a node
questions and gives it commands — without being a full node itself.

- **API** = a defined way for one program to talk to another.
- **RPC (Remote Procedure Call)** = call a function on another machine as if it
  were local: "run `getbalance` with this address" → get a result.
- **JSON-RPC over HTTP** = the simple flavor every blockchain uses: the request
  and response are JSON, sent as an HTTP POST.

```
POST /   →   {"method": "getbalance", "params": ["1E49..."], "id": 1}
             {"result": 5000000000, "id": 1}
```

`method + params` in, `result` out; `id` matches responses to requests.

## The Bitcoin/Ethereum way

`bitcoind` exposes JSON-RPC (`getbalance`, `sendrawtransaction`, `getblock`).
Ethereum exposes `eth_getBalance`, `eth_sendRawTransaction`, `eth_blockNumber` —
**this is literally what MetaMask talks to**, and renting a hosted endpoint
(Infura, Alchemy) is renting access to someone's node RPC.

## The code — `rpc.py`

A JSON-RPC server on stdlib `http.server`, wrapping a `Chain` + `Mempool`.

```python
class RpcServer:
    def __init__(self, chain, mempool):
        self.chain, self.mempool = chain, mempool
        self.methods = {"getheight": self.getheight, "gettip": self.gettip,
                        "getbalance": self.getbalance, "getblock": self.getblock,
                        "sendtransaction": self.sendtransaction, "mine": self.mine}

    def getheight(self):
        return self.chain.get_block(self.chain.last_hash()).height

    def getbalance(self, address):
        if not is_valid_address(address):
            raise ValueError("invalid address")
        return balance(self.chain, pubkeyhash_from_address(address))   # in blox

    def sendtransaction(self, tx_dict):                 # submit an already-signed tx
        tx = tx_from_dict(tx_dict)
        return {"accepted": self.mempool.add(tx, self.chain), "txid": tx.id.hex()}

    def mine(self, address):
        block = mine_block(self.chain, self.mempool,
                           _Payee(pubkeyhash_from_address(address)))
        return {"height": block.height, "hash": hash_hex(block)}

    def dispatch(self, request):                        # JSON-RPC request -> response
        fn = self.methods.get(request.get("method"))
        rid = request.get("id")
        if fn is None:
            return {"id": rid, "error": f"unknown method: {request.get('method')}"}
        try:
            params = request.get("params", [])
            result = fn(*params) if isinstance(params, list) else fn(**params)
            return {"id": rid, "result": result}
        except Exception as e:
            return {"id": rid, "error": str(e)}
```

Run it, then drive it with `curl`:

```bash
python3 -m minichain.rpc 8332 blockchain.db
curl -s -X POST http://127.0.0.1:8332 -d '{"method":"getheight","params":[],"id":1}'
#   {"id": 1, "result": 0}
```

## Learner questions

**Q: Does RPC need a node, or can anyone with curl call "the blockchain"?**
RPC always talks to a *specific node* — never a magical global ledger. curl
reaches one node's IP:port, and it answers from **its own copy** of the chain. You
need a node running; if you don't run one, you borrow someone else's (that's what
Infura/Alchemy sell).

**Q: Can curl *set* data, then?**
It can *read* freely (blockchain data is public). It can *submit* a write — but
only an **already-signed transaction**. There's no "set Alice's balance" method;
the only way to change state is a tx signed by the owner's key, which the whole
network validates (Check A + B). curl can *carry* a write, not *forge* one.
(Our toy's open `mine` method is a learning shortcut; real nodes lock the RPC to
localhost + a token, and there is no "mint me coins" method.)

**Q: Is RPC basically "give me this address, find its unspent amount"?**
Yes — that's exactly `getbalance(address)` (it runs the UTXO scan and sums). It's
one method among several; balances are *public*, so anyone can query any address.

**Q: When I write Solidity I see read and write functions — is that this RPC?**
Yes, and it maps cleanly. A `view` (read) function → the library sends
**`eth_call`**: the node runs it locally, returns the value, free, no state change
(like `getbalance`). A state-changing (write) function → the library builds a
**signed transaction** and sends **`eth_sendRawTransaction`**: gossiped → mempool
→ mined → every node executes it → state changes, costs gas (like
`sendtransaction`). Smart contracts don't change the RPC door; they add the **EVM**
behind it to run code.

## Checkpoint

Start the server, and from another terminal `curl` `getheight` (→ 0), `mine`
(→ height 1), `getbalance` (→ 5000000000 blox = 50 BLC), and an unknown method
(→ a clean `{"error": ...}`, not a crash). An external program just drove your
node over HTTP.
