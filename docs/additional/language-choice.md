# Why Python for learning, but Go/Rust in production

We built minichain in Python. No serious blockchain node is written in Python —
they're Go or (increasingly) Rust. Both facts are correct, for different reasons.
minichain itself is the clearest example of *why*.

## Python was the right choice — for learning

Python's slowness and simplicity let you reach **conceptual depth** fast:
consensus, UTXO, reorg, rollups — without fighting the language. That's the goal
of a course. Production flips the priorities: a node runs **24/7**, validates
**for the whole world**, holds **billions in value**, and must **never fork on a
subtle bug**. On those axes Python loses — and every reason shows up in your code.

## Measured on this machine

```
1) double-SHA256:  ~1.7M hashes/sec in Python
2) 20M loop:  1 thread 0.298s  vs  4 threads 0.298s   (speedup 1.00x)  <- the GIL
3) one small int in Python = 28 bytes   (a Rust u64 = 8 bytes)
```

## Reason 1 — raw speed (interpreted vs compiled)

Python did ~1.7M double-SHA256/sec; compiled Go/Rust do **10–50M/sec**
single-threaded. Your `mine()` and `is_valid_pow()` hammer the hash function, and
**initial block download** re-validates *millions* of blocks and *hundreds of
millions* of signatures. At Python's interpreted single-core speed that's
days-to-weeks; geth/reth do it in hours.

## Reason 2 — the GIL (the big one)

Your benchmark: **4 threads = 1.00× speedup.** Python's Global Interpreter Lock
runs one core of Python bytecode at a time. But a node is inherently parallel:
validate a 3,000-tx block, serve 50 peers, and mine — at once. Your
`validate_block` verifies signatures **sequentially**, and threads can't help:

```python
# minichain — sequential, GIL-bound
for tx in block.transactions:
    if not verify_transaction(tx, chain): return False
```

Go — goroutines across every core:
```go
var wg sync.WaitGroup
for i, tx := range txs { wg.Add(1)
    go func(i int, t Tx){ defer wg.Done(); ok[i] = verify(t) }(i, tx) }
wg.Wait()
```

Rust — one line with rayon:
```rust
use rayon::prelude::*;
let all_valid = txs.par_iter().all(|tx| verify(tx));   // all cores, no GIL
```

This is why `netnode.py` uses single-threaded `asyncio` — great for *I/O* (waiting
on peers), useless for parallel *validation*.

## Reason 3 — memory & GC

A Python int is 28 bytes; a Rust `u64` is 8. Scale it: Bitcoin's UTXO set is
~100M+ entries, Ethereum's state trie is hundreds of millions of accounts. Your
`find_utxos` builds dicts of boxed objects — gigabytes of *overhead* alone. And
Python's garbage collector adds unpredictable pauses (a 200ms stall can miss a
block). **Rust has no GC** (precise control, no pauses); **Go has a fast, tunable
GC** (the middle ground that makes it "good enough" for most chains).

## Reason 4 — safety & determinism (why Rust specifically)

A blockchain bug isn't a crash — it's **lost money or a chain split.** Rust's
compiler eliminates whole bug classes *before running*:

```rust
let utxos = &mut utxo_set;
thread::spawn(move || utxos.remove(&k));  // COMPILE ERROR: can't share &mut across threads
                                          // -> you MUST use a lock; a data race is impossible
```

No null, no use-after-free, exhaustive `match`. Python catches these (if at all)
at runtime, on mainnet, with real funds. Go is safer than Python but still has
`nil` panics and only *runtime*-detected races.

## Reason 5 — deployment

`cargo build` / `go build` → **one static binary** anyone can run identically.
Python needs an interpreter + `pip` deps + version juggling.

## Why Go first, why Rust became the "GOAT"

| | Go | Rust |
|---|---|---|
| Sweet spot | fast enough + simple + easy concurrency | max speed + compile-time safety |
| Memory | GC (tunable) | no GC, manual control |
| Runs | geth, Cosmos SDK, Tendermint, Hyperledger | Solana, Polkadot/Substrate, reth, most ZK provers |

- **Go won early**: easy to learn, fast compiles, goroutines make network-heavy
  node code pleasant. Most 2015–2020 chain infra is Go.
- **Rust became dominant recently** because: (1) **ZK rollups exploded**, and
  proof generation is the heaviest workload in crypto — the proving stacks
  (`arkworks`, `halo2`, `plonky2`, `risc0`) are Rust for C-level speed *with*
  safety; (2) performance clients like **reth** beat geth, and **Solana** chose
  Rust for throughput a GIL could never reach; (3) Rust→WASM smart contracts
  (Polkadot, NEAR, CosmWasm).

## Takeaway

> Python got you *understanding* fast. Production nodes are long-running,
> massively parallel, memory-heavy, money-critical systems — exactly where
> Python's interpreter, GIL, GC, and dynamic typing hurt. Go trades a little speed
> for simplicity; Rust gives C-level speed with compile-time safety, which is why
> it owns the two hardest frontiers: high-throughput clients and ZK proving.

Because you built minichain in Python, you know exactly what each piece does —
porting `consensus.py` or `account.py` to Go or Rust would let you *feel* every
one of these advantages first-hand.
