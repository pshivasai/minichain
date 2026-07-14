"""
netnode.py — Module 8: a REAL peer-to-peer node over TCP (asyncio).

This is the in-process `node.py` promoted to real networking. The protocol
logic is identical — gossip a tx if it's new+valid, propagate blocks, serve
IBD. Only the TRANSPORT changed: instead of calling a peer's method, we
serialize a message and write bytes to a socket; a background loop reads bytes,
deserializes, and dispatches to the right handler.

Wire format
-----------
TCP is a raw byte STREAM with no message boundaries, so we frame every message
as: [4-byte big-endian length][that many bytes of JSON]. The JSON is
{"type": "...", "data": ...}, where type is one of:
    tx        - a transaction to gossip           (data = tx dict)
    block     - a block to propagate              (data = block dict)
    getblocks - "send me blocks above this height" (data = {"from_height": h})
    blocks    - a batch of blocks (IBD response)  (data = [block dicts])

Run a node from the command line (see main() at the bottom):
    python -m minichain.netnode 9001                # first node
    python -m minichain.netnode 9002 <ip> 9001      # second node, dials the first
"""

import asyncio
import json
import struct

from . import coin
from .chain import Chain
from .mempool import Mempool, apply_block_to_mempool, mine_block
from .serialize import (block_from_dict, block_hash, block_to_dict,
                        tx_from_dict, tx_to_dict)


# --- framing: length-prefixed JSON over the byte stream -------------------

async def _read_msg(reader: asyncio.StreamReader) -> dict:
    header = await reader.readexactly(4)              # exactly 4 bytes = the length
    (length,) = struct.unpack(">I", header)
    payload = await reader.readexactly(length)        # then exactly that many bytes
    return json.loads(payload.decode())


async def _write_msg(writer: asyncio.StreamWriter, msg: dict) -> None:
    payload = json.dumps(msg).encode()
    writer.write(struct.pack(">I", len(payload)) + payload)   # length, then payload
    await writer.drain()


class NetNode:
    def __init__(self, host: str = "0.0.0.0", port: int = 8333, db_path: str = ":memory:"):
        # host "0.0.0.0" = accept connections on ALL network interfaces, so
        # machines OTHER than this laptop can reach us (see notes at bottom).
        self.host = host
        self.port = port
        self.chain = Chain.open(db_path)
        self.mempool = Mempool()
        self.peers: set[asyncio.StreamWriter] = set()
        self._server = None

    # --- connection lifecycle --------------------------------------------

    async def start_server(self) -> None:
        self._server = await asyncio.start_server(self._on_incoming, self.host, self.port)
        print(f"[{self.port}] listening on {self.host}:{self.port}")

    async def connect(self, host: str, port: int) -> None:
        """Dial another node. After connecting we ask it for any blocks we're
        missing (initial block download)."""
        reader, writer = await asyncio.open_connection(host, port)
        self.peers.add(writer)
        asyncio.create_task(self._read_loop(reader, writer))
        await _write_msg(writer, {"type": "getblocks",
                                  "data": {"from_height": self.height()}})
        print(f"[{self.port}] dialed {host}:{port}")

    async def _on_incoming(self, reader, writer) -> None:
        self.peers.add(writer)
        print(f"[{self.port}] peer connected: {writer.get_extra_info('peername')}")
        await self._read_loop(reader, writer)

    async def _read_loop(self, reader, writer) -> None:
        try:
            while True:
                await self._dispatch(await _read_msg(reader), writer)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass                                        # peer hung up
        finally:
            self.peers.discard(writer)
            writer.close()

    async def _broadcast(self, msg: dict, exclude=None) -> None:
        for w in list(self.peers):
            if w is exclude:
                continue
            try:
                await _write_msg(w, msg)
            except ConnectionError:
                self.peers.discard(w)

    # --- message handlers (the SAME logic as node.py, now over the wire) --

    async def _dispatch(self, msg: dict, origin) -> None:
        handler = {
            "tx": self._on_tx,
            "block": self._on_block,
            "getblocks": self._on_getblocks,
            "blocks": self._on_blocks,
        }.get(msg.get("type"))
        if handler:
            await handler(msg["data"], origin)

    async def _on_tx(self, data, origin) -> None:
        tx = tx_from_dict(data)
        if self.mempool.add(tx, self.chain):            # new & valid -> relay
            await self._broadcast({"type": "tx", "data": data}, exclude=origin)

    async def _on_block(self, data, origin) -> None:
        block = block_from_dict(data)
        if self.chain.get_block(block_hash(block)) is not None:
            return                                      # already have it
        old_tip = self.chain.last_hash()
        try:
            self.chain.add_block(block)                 # validates + fork choice
        except ValueError:
            return
        apply_block_to_mempool(self.chain, self.mempool, old_tip)   # handles reorgs
        await self._broadcast({"type": "block", "data": data}, exclude=origin)

    async def _on_getblocks(self, data, origin) -> None:
        newer = [b for b in self.chain.iter_blocks() if b.height > data["from_height"]]
        newer.reverse()                                 # oldest-first
        await _write_msg(origin, {"type": "blocks",
                                  "data": [block_to_dict(b) for b in newer]})

    async def _on_blocks(self, data, origin) -> None:
        for d in data:                                  # apply oldest-first
            await self._on_block(d, origin)

    # --- actions ----------------------------------------------------------

    def height(self) -> int:
        return self.chain.get_block(self.chain.last_hash()).height

    async def broadcast_transaction(self, tx) -> None:
        if self.mempool.add(tx, self.chain):
            await self._broadcast({"type": "tx", "data": tx_to_dict(tx)})

    async def mine(self, miner_wallet):
        # NOTE: mining grinds the CPU synchronously and briefly blocks the event
        # loop. Fine for a demo; a real node offloads it to a thread/process.
        block = mine_block(self.chain, self.mempool, miner_wallet)
        await self._broadcast({"type": "block", "data": block_to_dict(block)})
        return block


# --- command-line entry point ---------------------------------------------

async def _main() -> None:
    import sys

    from .utxo import balance
    from .wallet import Wallet

    if len(sys.argv) < 2:
        print("usage: python -m minichain.netnode <port> [peer_host peer_port]")
        return

    port = int(sys.argv[1])
    node = NetNode(host="0.0.0.0", port=port)
    await node.start_server()
    if len(sys.argv) >= 4:
        await node.connect(sys.argv[2], int(sys.argv[3]))

    wallet = Wallet.new()
    print(f"[{port}] wallet address: {wallet.address()}")
    print("commands:  mine | height | bal | peers | quit")

    while True:
        cmd = (await asyncio.to_thread(input, f"[{port}]> ")).strip()
        if cmd == "mine":
            b = await node.mine(wallet)
            print(f"  mined height {b.height}, sent to {len(node.peers)} peer(s)")
        elif cmd == "height":
            print("  height:", node.height())
        elif cmd == "bal":
            print(f"  {balance(node.chain, wallet.public_key_hash()) // coin.COIN} BLC")
        elif cmd == "peers":
            print("  peers:", len(node.peers))
        elif cmd in ("quit", "exit"):
            break


def main() -> None:
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
