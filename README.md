# minichain — BlockCoin

A small but **complete** blockchain, written from scratch in Python: proof-of-work,
a UTXO ledger with real secp256k1 signatures, full block validation, a fee market,
peer-to-peer networking (in-process **and** real TCP), and fork-choice with chain
reorganization. It runs its own currency, **BlockCoin (BLC)**.

Built as a learning project to understand how Bitcoin actually works — every layer
is implemented and explainable, not glued together from a library.

- **~14 modules**, one responsibility each
- **33 tests**, all passing
- **Only one dependency** (`cryptography`, for secp256k1); everything else is the standard library

---

## Highlights

- **Your own coin** — BlockCoin with a Bitcoin-style capped supply and halving schedule, defined in one file.
- **Proof of work** — mining, a compact difficulty target (`nBits`), and a validity check anyone can run cheaply.
- **Real cryptography** — secp256k1 keypairs, ECDSA signatures, and Base58Check addresses (with checksums).
- **UTXO model** — no account balances; a balance is computed from unspent outputs, exactly like Bitcoin.
- **Full validation** — blocks are rejected unless PoW, Merkle root, transaction ids, coinbase rules, and every signature check out.
- **Merkle trees + SPV** — prove a transaction is in a block with ~log₂(n) hashes.
- **Mempool + fee market** — pending transactions are selected by fee; miners earn `reward + fees`.
- **Peer-to-peer** — transaction gossip, block propagation, and initial block download, as an in-process simulation *and* over real TCP sockets with `asyncio`.
- **Fork choice + reorg** — the heaviest chain wins; orphaned transactions return to the mempool.

---

## Quick start

```bash
# from this directory (the one containing this README)
python3 -m pip install -r requirements.txt

# run the whole test suite
for m in test_wallet test_utxo test_txbuild test_validate test_mempool test_node test_reorg; do
  python3 -m tests.$m
done
```

### Use it as a wallet + miner (single node)

```bash
python3 app.py address                     # create/show your wallet address
python3 app.py mine                        # mine a block — reward goes to you
python3 app.py balance                     # your balance
python3 app.py send <address> 10 1         # pay someone 10 BLC with a 1 BLC fee
python3 app.py print                       # print the chain, tip -> genesis
```

State persists between runs: the chain in `blockchain.db`, your key in
`wallet.pem`. **Guard `wallet.pem` — it is the money; anyone who reads it can
spend your coins.** (Single-node note: because you also mine, sending coins can
*raise* your balance — you collect the block reward and fee yourself.)

### Run a live P2P network (real TCP)

```bash
# terminal 1 — start a node listening on port 9001
python3 -m minichain.netnode 9001

# terminal 2 — start a second node and dial the first
python3 -m minichain.netnode 9002 127.0.0.1 9001
```

Then type commands into either node: `mine`, `height`, `bal`, `peers`, `quit`.
Mine on one and watch the other's `height` climb — blocks cross a real socket.
To connect two different machines on the same network, replace `127.0.0.1` with the
first machine's LAN IP (e.g. `192.168.1.42`); the node listens on `0.0.0.0`.

---

## Architecture

A node is a stack of layers under an application:

```
 ┌─────────────────────────────────────────────┐
 │  CLI / demos            (application)         │
 ├─────────────────────────────────────────────┤
 │  node.py / netnode.py   (P2P: gossip, sync)   │
 │  mempool.py             (pending txs, mining) │
 │  validate.py            (consensus rules)     │
 │  consensus.py           (proof of work)       │
 │  txbuild.py / utxo.py   (spend, balances)     │
 │  tx.py / wallet.py      (coins, keys)         │
 │  block.py / merkle.py   (block structure)     │
 │  serialize.py           (bytes on wire/disk)  │
 │  chain.py               (block DB + fork choice) │
 │  coin.py                (monetary policy)     │
 └─────────────────────────────────────────────┘
```

### Package layout

```
minichain/
├── coin.py        # BlockCoin identity + monetary policy (reward, halving, supply)
├── block.py       # BlockHeader (split from body) + Block
├── serialize.py   # fixed 80-byte header hashing + JSON block (de)serialization
├── chain.py       # SQLite-backed block store, tip pointer, iterator, fork choice
├── consensus.py   # proof of work: mine, difficulty target, is_valid_pow
├── wallet.py      # secp256k1 keys, signing/verifying, Base58Check addresses
├── tx.py          # Transaction / TxInput / TxOutput, coinbase, tx hashing
├── utxo.py        # unspent-output scan, balance, coin selection
├── txbuild.py     # build + sign a spend, verify (Check A + Check B), fees
├── merkle.py      # Merkle root + inclusion proofs (SPV)
├── validate.py    # validate_block: the full consensus rulebook
├── mempool.py     # pending-tx pool + fee-based mining loop + reorg reconciliation
├── node.py        # in-process P2P node (gossip, propagation, IBD)
└── netnode.py     # real TCP P2P node over asyncio
tests/             # test_wallet, test_utxo, test_txbuild, test_validate,
                   # test_mempool, test_node, test_reorg
```

---

## How a transaction flows

```
 wallet builds + signs a tx  (txbuild.new_transaction)
        │
        ▼
 gossiped to peers  →  each validates it (Check A + Check B)  →  mempool
        │
        ▼
 a miner selects it by fee, adds a coinbase, mines a block  (mempool.mine_block)
        │
        ▼
 block gossiped  →  each peer runs validate_block  →  appended to the chain
        │
        ▼
 fork choice picks the heaviest chain (reorg if needed); the UTXO set updates,
 the tx leaves every mempool, and balances change.
```

---

## BlockCoin (the currency)

Defined entirely in `coin.py`:

| Property | Value |
|---|---|
| Name / ticker | BlockCoin / BLC |
| Smallest unit | 1 BLC = 100,000,000 *blox* (like satoshis) |
| Initial block reward | 50 BLC |
| Halving interval | every 10 blocks (Bitcoin: 210,000) — small so halvings are visible fast |
| Total supply | ~1000 BLC (capped by the halving schedule) |

The tiny halving interval is deliberate: you can watch the reward drop 50 → 25 → 12.5
within a short mining session.

---

## Key design decisions

- **Header split from body.** The block header is its own struct so fork choice and SPV can hash/transfer headers alone. Height is stored explicitly so competing chains can be compared.
- **Hash = SHA-256 of the *header*, over a fixed 80-byte layout.** Fixed bytes (via `struct`) guarantee every node computes the identical hash — a consensus requirement. JSON is used only for storage/wire, never for the hash.
- **The output carries its lock as a field** (`pub_key_hash`) rather than hard-coding unlock logic — leaving a clean seam for a real Script engine later.
- **Two-transport P2P.** The protocol logic lives in transport-agnostic methods; `node.py` calls them directly (testable in-process) and `netnode.py` feeds the same methods from TCP sockets.
- **Fork choice by cumulative work**, not block count — the precise rule (equivalent to "longest" only under constant difficulty).

---

## What's simplified vs. production

This is a learning node, and these gaps are intentional and known:

- **Serialization** is JSON (readable) rather than a compact binary format.
- **No difficulty retargeting** — difficulty is a fixed constant (the retargeting hooks exist in `consensus.py` but the logic is left as an exercise).
- **P2P has no hardening** — no encryption, authentication, peer discovery, DoS protection, or orphan buffering. Fine for a LAN demo; not for the open internet.
- **Validation doesn't yet check UTXO availability across branches** — double-spends are caught by the mempool and signatures, not by a per-branch UTXO set.
- **Mining blocks the event loop** in the TCP node (a real node offloads it).

---

## Possible next steps

- **Bitcoin Script** — replace the fixed `pub_key_hash` lock with a stack machine (P2PKH, P2SH).
- **JSON-RPC / HTTP API** — the interface exchanges and wallets integrate against.
- **Difficulty retargeting** — self-adjusting difficulty from block timestamps.
- **Account model + rollup concepts** — contrast with Ethereum; a bridge toward L2s.
- **Harden the P2P layer** — encryption, peer discovery (`getaddr`/`addr` + seeds), ban-scoring.

---

*Built module by module, design-first, with a runnable checkpoint and tests at every step.*
