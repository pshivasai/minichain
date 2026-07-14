# Chapter 2 — Persistence

## The idea

A block in a variable vanishes when the program ends. A real node must **survive
restarts** and hold thousands of blocks, so blocks go into a database. Three
concepts do all the work:

- **Blocks stored by hash** — a key→value store: `key = block_hash`,
  `value = serialized block`.
- **The "tip" pointer** — one special key (`b"last"`) holds the hash of the newest
  block, so you can find where the chain ends without scanning.
- **Walking backwards** — there is no "list of blocks." You start at the tip and
  follow each block's `prev_hash` to its parent, down to genesis. The `prev_hash`
  links *are* the chain.

## The Bitcoin way

Bitcoin splits this into **two** databases: block data in append-only flat files
(`blk*.dat`) with a LevelDB index, and a *separate* LevelDB "chainstate" holding
the UTXO set (fast, read/written constantly). We use one SQLite table as a
key-value store — the teaching-scale version.

## The code — `chain.py` (storage core)

> This chapter shows the **first version** of `add_block` (just store + advance).
> Chapter 3 adds a proof-of-work check to it, and Chapter 9 upgrades it to full
> fork choice. Here we focus on storage.

```python
import sqlite3
LAST_KEY = b"last"

class Chain:
    @classmethod
    def open(cls, path=":memory:"):
        conn = sqlite3.connect(path)
        conn.execute("CREATE TABLE IF NOT EXISTS kv (k BLOB PRIMARY KEY, v BLOB)")
        chain = cls(conn)
        if chain._get(LAST_KEY) is None:      # brand-new DB
            chain._create_genesis()
        return chain

    def _put(self, k, v):
        self.conn.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", (k, v))
        self.conn.commit()

    def _get(self, k):
        row = self.conn.execute("SELECT v FROM kv WHERE k = ?", (k,)).fetchone()
        return row[0] if row else None

    def last_hash(self):
        return self._get(LAST_KEY)

    def get_block(self, h):
        raw = self._get(h)
        return deserialize_block(raw) if raw else None

    # first version — later gains PoW + fork choice:
    def add_block(self, block):
        h = block_hash(block)
        self._put(h, serialize_block(block))   # store under its hash
        self._put(LAST_KEY, h)                 # move the tip
        return h

    def iter_blocks(self):
        h = self.last_hash()
        while h:
            block = self.get_block(h)
            yield block
            h = block.header.prev_hash or None  # genesis has prev_hash b"" -> stop
```

### The iterator + a tamper check

`validate_links` walks tip→genesis and, for each block, **re-hashes its parent's
actual content** and checks it still equals the hash the child points to:

```python
def validate_links(self) -> bool:
    child = None
    for parent in self.iter_blocks():          # newest first
        if child is not None:
            if child.header.prev_hash != block_hash(parent):
                return False                   # link broken (tampered)
        child = parent
    return True
```

## Learner questions

**Q: Why do we need the `b"last"` pointer — why not just remember genesis and walk
*forwards*?**
Because forwards is impossible cheaply: a block knows its *parent* (`prev_hash`),
not its children. To go forward you'd need to store child-pointers for every
block. Backwards from the tip is a single, natural direction — which is why the
tip pointer exists.

**Q: I noticed `validate_links` seems almost trivial — the `prev_hash` and the key
we look the parent up by are the same value. So what does it actually catch?**
Great observation — this is **content-addressed storage**. Because a block is
stored *under its own hash*, looking it up by `prev_hash` means "of course its
hash equals `prev_hash`." So the check is only meaningful for **tampering**:
if someone edits a stored block's bytes but leaves it under its old key,
re-hashing its *content* no longer matches the key — and `validate_links` catches
exactly that. (Caveat from Chapter 6: right now the header doesn't yet commit to
the transactions, so *body* tampering slips through until we add the merkle root.)

**Q: You built a genesis block and a coinbase transaction separately — they
weren't using the same code. Is that fine?**
No — that was a real inconsistency, and spotting it prevented a future bug. The
fix: genesis must use the *same* `new_coinbase` factory as every other block, so
its transaction gets a proper `id` (`id == hash()`). Otherwise a later validation
rule ("every tx's id must equal its recomputed hash") would fail on genesis. The
lesson: **when two things do the same job but are built differently, that's a bug
waiting to happen.**

## Checkpoint

Open a chain, add two blocks, close the DB, **reopen a fresh `Chain` from disk**,
and walk it tip→genesis. The blocks survive; each block's `prev_hash` equals the
hash of the one below it. Then tamper a stored block's header and confirm
`validate_links()` returns `False`.
