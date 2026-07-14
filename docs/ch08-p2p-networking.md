# Chapter 8 — Peer-to-peer networking

## The idea

A blockchain is only decentralized if nodes talk to each other with **no central
server**. This is distributed systems, not cryptography. The vocabulary:

- **Node** = one computer running the software. **IP:port** = its address.
  **Socket** = an open byte-pipe between two of them. **TCP** = the rulebook that
  makes it reliable. **Peer** = another node you're connected to.
- **Client-server** (everyone talks to one center — the flaw in most tutorials)
  vs. **peer-to-peer** (each node knows a few peers; info spreads node-to-node).
- **Gossip**: when you hear something new, tell your peers, who tell theirs — a
  rumor reaches everyone in seconds without a coordinator.

A P2P node does exactly three jobs: **gossip transactions**, **propagate blocks**,
and **initial block download (IBD)** — catch a fresh node up. Notice these are
why we built the mempool (an inbox for gossiped txs) and `validate_block` (a
bouncer for gossiped blocks) first.

## Design choice: learn the logic, then swap the transport

We build the protocol **in-process first** (`node.py`): a `Node` is chain +
mempool + peers, and "sending a message" is calling a peer's method. This is
deterministic and testable. Then `netnode.py` swaps the transport for real
`asyncio` TCP without changing the logic.

## The code — `node.py`

```python
class Node:
    def __init__(self, name, chain):
        self.name, self.chain = name, chain
        self.mempool = Mempool()
        self.peers = []

    def connect(self, other):                           # two-way link
        if other is not self and other not in self.peers:
            self.peers.append(other); other.peers.append(self)

    def receive_transaction(self, tx):                  # gossip a tx
        if self.mempool.add(tx, self.chain):            # True => new & valid
            for peer in self.peers:
                peer.receive_transaction(tx)            # relay onward
    submit_transaction = receive_transaction

    def mine(self, miner_wallet):
        block = mine_block(self.chain, self.mempool, miner_wallet)
        for peer in self.peers:
            peer.receive_block(block)
        return block

    def receive_block(self, block):                     # propagate a block
        if self.chain.get_block(block_hash(block)) is not None:
            return                                      # dedup
        old_tip = self.chain.last_hash()
        try:
            self.chain.add_block(block)                 # validates + fork choice
        except ValueError:
            return
        apply_block_to_mempool(self.chain, self.mempool, old_tip)
        for peer in self.peers:
            peer.receive_block(block)

    # IBD: catch a fresh node up
    def height(self):
        return self.chain.get_block(self.chain.last_hash()).height
    def blocks_since(self, h):
        newer = [b for b in self.chain.iter_blocks() if b.height > h]
        newer.reverse(); return newer                   # oldest-first
    def sync_from(self, peer):
        for block in peer.blocks_since(self.height()):
            self.receive_block(block)
```

The single check `if self.mempool.add(...)` gives gossip **de-duplication +
validity filtering** at once — and it's what makes gossip *terminate* (once you've
seen a message, `add` returns `False`, so you don't relay again, even in a cycle).

## The code — `netnode.py` (real TCP)

Same logic, real sockets. TCP is a raw byte *stream*, so we **frame** each message
as `[4-byte length][JSON payload]`, where the JSON is `{"type": ..., "data": ...}`
with types `tx`, `block`, `getblocks`, `blocks`.

```python
async def _read_msg(reader):
    (length,) = struct.unpack(">I", await reader.readexactly(4))
    return json.loads((await reader.readexactly(length)).decode())

async def _write_msg(writer, msg):
    payload = json.dumps(msg).encode()
    writer.write(struct.pack(">I", len(payload)) + payload)
    await writer.drain()
```

A `NetNode` runs `asyncio.start_server`, keeps a set of peer `writer`s, reads
messages in a background loop, and dispatches each to the *same* handlers as
`node.py`. Run it:

```bash
python -m minichain.netnode 9001                 # node A
python -m minichain.netnode 9002 127.0.0.1 9001  # node B, dials A
```

(See `../minichain/netnode.py` for the full file.)

## Learner questions

**Q: Does a new Bitcoin node download *all* blocks from genesis?**
A **full node** — yes, and validates every one (that's what "trustless" means),
though `assumevalid` skips re-checking old *signatures* below a shipped checkpoint,
and a **pruned** node validates everything then deletes old block data (keeping
the UTXO set). A **light/SPV** client downloads only headers + Merkle proofs.
Genesis-download is how a full node proves the current UTXO set is legitimate.

**Q: If peers are strangers, how is P2P *secure*?**
The key insight: **security does not come from trusting peers — it comes from
every node validating everything.** A malicious peer *can* send a fake block; your
node just runs `validate_block` and rejects it. The data is self-verifying, so the
transport can be hostile. Separately, real software defends against **eclipse**
(surround you with attacker nodes → connect to *diverse* peers), **Sybil** (fake
identities → doesn't break validation), **DoS** (ban-scoring, rate limits), and
eavesdropping (Bitcoin's BIP-324 added encryption in 2023).

**Q: What do real P2P systems use?**
Bitcoin: its own **binary** protocol over raw TCP (`version`/`inv`/`getdata`/
`block`…), not JSON. Ethereum execution: **devp2p/RLPx** (encrypted +
authenticated). Ethereum consensus, IPFS, Polkadot: **libp2p**, a modular
framework handling encryption (Noise), multiplexing, discovery (Kademlia DHT), and
NAT traversal.

**Q: How does a fresh node find peers to connect to — and are they "nearby"?**
There is no "nearby" — P2P is by **IP over the internet**, not geography (Bitcoin
even *prefers* diverse, far peers, to resist eclipse). A new node bootstraps from
**DNS seeds** (hardcoded hostnames that return lists of live node IPs), then
**gossips peer addresses** (`getaddr`/`addr`) to learn hundreds more, and saves
them to disk for next time. You can also pin peers manually — which is what our
`connect(host, port)` does.

## Checkpoint

Put three in-process nodes in a line `A—B—C` (A and C not directly connected).
Submit a transaction at A and confirm it reaches C's mempool (relayed via B), that
an invalid tx doesn't spread, and that gossip terminates in an `A—B—C—A` cycle.
Then run two `NetNode`s over real TCP, mine on one, and watch the other's height
climb. Finally, spin up a fresh node and `sync_from` a peer to catch it up (IBD).
