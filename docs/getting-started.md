# Getting started — the face of the app

Everything in the chapters is the *machinery* inside `minichain/`. This page is
the **face**: the two files you actually run once you have the code —
`main.py` and `app.py`. If someone hands you this project, start here.

## Before you start

You need Python 3.11+ and one library:

```bash
python3 -m pip install -r requirements.txt   # installs `cryptography`
```

Run everything **from the project root** — the folder that contains `main.py`,
`app.py`, and the `minichain/` package. All commands below assume you're there.

## `main.py` — the front door

`main.py` doesn't *do* anything to the chain. It's the welcome screen: run it to
see what BlockCoin is and what you can do next.

```bash
python3 main.py
```

It prints the currency's rules (1 BLC = 100,000,000 blox, 50 BLC reward, halving
every 10 blocks), whether a local chain exists yet and how tall it is, and the
menu of commands. Think of it as the map you check before doing anything —
harmless to run any time.

## `app.py` — actually using BlockCoin

`app.py` is the real application: a single-node **wallet + miner** on your own
machine. Each command is its own run of the program; state is saved to disk
between runs, so you can close the terminal and come back.

| Command | What it does |
|---|---|
| `python3 app.py address` | create (first time) and show your wallet address |
| `python3 app.py mine` | mine one block — the reward is paid to *you* |
| `python3 app.py balance [address]` | show a balance (yours if no address given) |
| `python3 app.py send <address> <BLC> [fee]` | pay someone; mined immediately |
| `python3 app.py print` | print the chain from newest block down to genesis |

### What gets saved

Two files appear in the folder you run from:

- **`blockchain.db`** — the whole chain (an SQLite file).
- **`wallet.pem`** — your wallet's private key.

> ⚠️ **`wallet.pem` *is* your money.** Anyone who can read that file can spend
> your coins. Never share it or commit it to git. Losing it means losing the
> coins locked to that wallet — there is no "reset password."

## A first session, start to finish

```bash
# 1. see what this is
python3 main.py

# 2. create your wallet (prints your address; makes wallet.pem)
python3 app.py address
#   1E496AAGw4F9SEd5U1yek29mTSoSbMGuLa

# 3. mine a block to earn some coins
python3 app.py mine
#   mined block 1 (00000c57...); balance now: 50.00000000 BLC

# 4. check your balance
python3 app.py balance
#   50.00000000 BLC

# 5. pay someone 10 BLC with a 1 BLC fee (use a real address)
python3 app.py send 1KhBWUvkAFhQSW4imbH8ozn1ry3f5Xoeca 10 1
#   sent 10 BLC ... confirmed in block 2

# 6. look at the chain you've built
python3 app.py print
#   height 2  000007e6...  txs=2  prev=00000c57...
#   height 1  00000c57...  txs=1  prev=48b1c443...
#   height 0  48b1c443...  txs=1  prev=(genesis)
```

### "I sent coins but my balance went *up*?!"

That's correct on a **single node**. Because you're also the miner of the block
that confirms your payment, you collect that block's reward *and* the fee. So:
`your change + block reward + fee`. On a real multi-machine network a *different*
miner would earn that reward — see the networked node below.

## Want more than one machine?

`app.py` is one node talking to itself. To run a real peer-to-peer network across
terminals or machines, use the networked node instead:

```bash
python3 -m minichain.netnode 9001                 # first node
python3 -m minichain.netnode 9002 127.0.0.1 9001  # second node, dials the first
```

Then type `mine` / `height` / `bal` into either node and watch blocks cross the
wire. (Chapter 8 explains how this works.)

## Starting over

To wipe your local state and begin fresh, just delete the two files:

```bash
rm blockchain.db wallet.pem
```

The next `app.py` command recreates them (a brand-new genesis chain and a
brand-new wallet).

## The one-line mental model

> **`main.py`** tells you what BlockCoin is and how to use it.
> **`app.py`** is you using it — a wallet and a miner on one machine.
> **`minichain.netnode`** is many machines using it together.
