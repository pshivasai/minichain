"""
chain.py — Module 2: the chain on disk.

A blockchain database is really just two ideas on top of a key-value store:
  1. every block is stored under its own hash
  2. one special key ("last") remembers the tip (newest block)
To read the chain you start at the tip and follow prev_hash links backwards.

We use SQLite as a dumb key-value store (one table of k/v BLOBs) so there's
zero to install. Bitcoin uses LevelDB for the same job — see the notes below.
"""

import sqlite3
import time

from . import coin
from .block import Block, BlockHeader
from .serialize import block_hash, deserialize_block, serialize_block
from .tx import Transaction, TxInput, TxOutput, new_coinbase
from .consensus import bits_to_target, mine
from .merkle import block_merkle_root
from .validate import validate_block


def _block_work(bits: int) -> int:
    """How much expected hashing a block with this difficulty represents.
    Lower target -> more work. This is Bitcoin's 'chainwork' per block; summing
    it along a branch gives the total work used to compare competing chains."""
    return (1 << 256) // (bits_to_target(bits) + 1)

LAST_KEY = b"last"   # the one key that points at the tip of the chain

# Genesis is hardcoded (like Bitcoin's) so every node independently builds the
# SAME first block and agrees from block zero. Never use the wall clock here.
GENESIS_TIMESTAMP = 1_700_000_000


class Chain:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    @classmethod
    def open(cls, path: str = "chain.db") -> "Chain":
        """Open (or create) the DB. If it's empty, mint the genesis block."""
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE IF NOT EXISTS kv (k BLOB PRIMARY KEY, v BLOB)")
        chain = cls(conn)
        if chain._get(LAST_KEY) is None:   # brand-new database
            chain._create_genesis()
        return chain

    # --- raw key/value helpers (the whole "storage engine") ---------------

    def _put(self, k: bytes, v: bytes) -> None:
        self.conn.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", (k, v))
        self.conn.commit()

    def _get(self, k: bytes):
        row = self.conn.execute("SELECT v FROM kv WHERE k = ?", (k,)).fetchone()
        return row[0] if row else None

    # --- chain operations -------------------------------------------------

    def last_hash(self) -> bytes:
        """The hash of the tip (newest) block."""
        return self._get(LAST_KEY)

    def get_block(self, h: bytes) -> Block | None:
        raw = self._get(h)
        return deserialize_block(raw) if raw else None

    def add_block(self, block: Block) -> bytes:
        """Validate and store a block (even if it's on a side branch), then
        make the HEAVIEST known tip the active chain. Switching to a different
        branch here is a reorganization ('reorg')."""
        if not validate_block(self, block):
            raise ValueError("rejected: invalid block")

        h = block_hash(block)
        # its parent must be known (unless this is genesis), so the block
        # connects to real history rather than floating free (an "orphan").
        if block.height == 0:
            parent_work = 0
        else:
            pw = self._get(b"cw:" + block.header.prev_hash)
            if pw is None:
                raise ValueError("rejected: parent not found")
            parent_work = int(pw)

        cumulative_work = parent_work + _block_work(block.header.bits)
        self._put(h, serialize_block(block))                 # store the block
        self._put(b"cw:" + h, str(cumulative_work).encode())  # and its total work

        # fork choice: activate this block only if its branch now has strictly
        # MORE work than the current tip (ties keep the block we saw first).
        tip = self.last_hash()
        tip_work = int(self._get(b"cw:" + tip)) if tip else -1
        if cumulative_work > tip_work:
            self._put(LAST_KEY, h)
        return h

    def _create_genesis(self) -> None:
        # Use the SAME coinbase factory as every other block, so genesis has a
        # proper id too. Its output is locked to a placeholder hash nobody owns
        # -> the genesis reward is unspendable, exactly like Bitcoin's.
        coinbase = new_coinbase(pub_key_hash=b"genesis",
                                reward=coin.block_reward(0), height=0)
        genesis = Block(
            header=BlockHeader(version=1, prev_hash=b"", merkle_root=b"",
                               timestamp=GENESIS_TIMESTAMP, bits=0, nonce=0),
            height=0,
            transactions=[coinbase],
        )
        genesis.header.merkle_root = block_merkle_root(genesis)   # commit the tx
        self.add_block(genesis)

    def iter_blocks(self):
        """Walk the chain tip -> genesis, following prev_hash links.
        This is a generator: `for block in chain.iter_blocks(): ...`"""
        h = self.last_hash()
        while h:
            block = self.get_block(h)
            yield block
            h = block.header.prev_hash or None   # genesis has prev_hash b"" -> stop
    
    def validate_links(self) -> bool:
        """Walk tip -> genesis. For each block, re-hash its parent's actual
        content and confirm it still matches the child's prev_hash. Catches
        tampering: a stored block edited after the fact no longer hashes to
        the key it's filed under. Returns False on the first broken link."""
        child = None                     # the block we saw on the previous step
        for parent in self.iter_blocks():   # yields tip first, then downward
            if child is not None:
                # `parent` is the block `child` claims as its previous block.
                if child.header.prev_hash != block_hash(parent):
                    return False         # link broken (tampered or mismatched)
            child = parent               # this parent becomes the next child
        return True                      # reached genesis with every link intact

    def reorg_diff(self, old_tip: bytes, new_tip: bytes):
        """The tip moved old_tip -> new_tip. Return (disconnected, connected):
        blocks that LEFT the active chain and blocks that JOINED it, found by
        walking both branches back to their common ancestor. Each list is
        newest-first. For a plain extension, disconnected is empty."""
        old_hashes = set()
        h = old_tip
        while h:
            old_hashes.add(h)
            h = self.get_block(h).header.prev_hash or None

        connected = []                       # new-branch blocks above the ancestor
        h = new_tip
        while h and h not in old_hashes:
            b = self.get_block(h)
            connected.append(b)
            h = b.header.prev_hash or None
        ancestor = h                         # first hash shared with the old branch

        disconnected = []                    # old-branch blocks above the ancestor
        h = old_tip
        while h and h != ancestor:
            b = self.get_block(h)
            disconnected.append(b)
            h = b.header.prev_hash or None
        return disconnected, connected


def build_next_block(chain: Chain, txs: list[Transaction]) -> Block:
    """Construct a block that links onto the current tip (no mining yet).
    prev_hash = tip's hash, height = tip height + 1."""
    tip_hash = chain.last_hash()
    tip = chain.get_block(tip_hash)

    block = Block(
        header=BlockHeader(version=1, prev_hash=tip_hash, merkle_root=b"",
                           timestamp=int(time.time()), bits=0, nonce=0),
        height=tip.height + 1,
        transactions=txs,
    )

    block.header.merkle_root = block_merkle_root(block)   # commit txs before mining
    mine(block)
    return block
    

