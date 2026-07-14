# Build a Blockchain From Scratch — the BlockCoin book

A hands-on course that builds a complete, networked blockchain in Python, one
module at a time. It is written for someone who can program but is **new to
blockchains** (and picking up a few Python/Go/crypto ideas along the way).

Every chapter follows the same rhythm:

1. **The idea & the "why"** — the problem this layer solves, and its tradeoffs.
2. **The Bitcoin (and sometimes Ethereum) way** — how production does it.
3. **The code** — the actual, working module, with commentary.
4. **Learner questions** — the real doubts that came up while building it, answered.
5. **Checkpoint** — something you can run to prove it works.

The result is **BlockCoin (BLC)** — a chain with its own currency, proof-of-work,
real signatures, a fee market, peer-to-peer networking, and fork resolution.

## Philosophy

- **Design-first, from scratch.** We decide the shape of the data before writing
  code, because early data-structure choices decide whether the *hard* features
  (reorg, SPV, Script) are easy or impossible later.
- **Runnable at every step.** No module is "done" until you can run it.
- **Honest about simplifications.** Where we cut a corner vs. real Bitcoin, we say so.

## The stack

| Concern | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | fastest path to *conceptual* depth |
| Storage | SQLite as a key-value store | zero install; mirrors Bitcoin's LevelDB role |
| Hashing | SHA-256 (double), over a fixed byte layout | matches Bitcoin; deterministic across machines |
| Signatures | secp256k1 + ECDSA (`cryptography`) | Bitcoin's exact curve |
| Networking | `asyncio` TCP | maps onto real P2P |

Only one third-party package is used: `cryptography`. Everything else is the
standard library.

## Table of contents

| Ch | Module | You build |
|----|--------|-----------|
| 0 | [Scaffold & currency](ch00-scaffold-and-currency.md) | project layout, `BlockCoin`, the core types |
| 1 | [Hashing & serialization](ch01-hashing-and-serialization.md) | a block's identity vs. its storage form |
| 2 | [Persistence](ch02-persistence.md) | a chain on disk, iterator, tamper check |
| 3 | [Proof of work](ch03-proof-of-work.md) | mining, difficulty, the target |
| 4 | [Wallets & cryptography](ch04-wallets-and-crypto.md) | keys, signatures, addresses |
| 5 | [Transactions & the UTXO set](ch05-transactions-and-utxo.md) | balances, spending, signing |
| 6 | [Merkle trees & validation](ch06-merkle-and-validation.md) | commit txs, reject bad blocks, SPV |
| 7 | [Mempool & mining loop](ch07-mempool-and-mining.md) | pending pool, fees, auto-mining |
| 8 | [Peer-to-peer networking](ch08-p2p-networking.md) | gossip, propagation, IBD, real TCP |
| 9 | [Fork choice & reorg](ch09-fork-choice-and-reorg.md) | heaviest chain, reorganization, finality |

## How to read it

Read in order — each chapter depends on the ones before. Type the code yourself
if you can; the understanding sticks far better than copying. When you hit a
"Learner question," try to answer it before reading the answer.

*The full source lives in `../minichain/`; the tests in `../tests/`.*
