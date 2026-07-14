# Chapter 0 — Scaffold & currency

## The idea

Before any blockchain logic, we decide two things: **the package layout** (so each
concern has a home) and **the currency** (the economic rules the whole node reads
from one place). Getting the currency into its own file early means every later
layer — coinbase, mining, balances — imports its rules instead of hard-coding
numbers.

We're building **BlockCoin (BLC)**, a Bitcoin-shaped currency with tiny numbers so
you can *watch* a halving happen in seconds instead of every four years.

## The package layout

```
minichain/
├── coin.py        # currency identity + monetary policy
├── block.py       # block + header types
├── tx.py          # transaction types
├── serialize.py   # hashing + (de)serialization
├── chain.py       # the chain on disk + fork choice
├── consensus.py   # proof of work
├── wallet.py      # keys, signatures, addresses
├── utxo.py        # unspent outputs, balances
├── txbuild.py     # build/sign/verify spends
├── merkle.py      # Merkle tree + proofs
├── validate.py    # full block validation
├── mempool.py     # pending pool + mining loop
├── node.py        # in-process P2P node
└── netnode.py     # real TCP P2P node
```

In Python a **package** is just a directory (with an `__init__.py`), and a
**module** is a file. Names starting without an underscore are the public API;
`_helpers` are internal.

## coin.py — the monetary policy

The single source of economic truth. Money is stored as **integers of the
smallest unit** (`blox`), never floats — floats lose precision, which is fatal in
a ledger. The reward **halves** every few blocks and floors to zero, which is what
makes the total supply finite.

```python
NAME = "BlockCoin"
TICKER = "BLC"
SUBUNIT_NAME = "blox"
COIN = 100_000_000            # blox per 1 BLC (like BTC/satoshi)

INITIAL_REWARD = 50 * COIN
HALVING_INTERVAL = 10         # Bitcoin: 210_000

def block_reward(height: int) -> int:
    halvings = height // HALVING_INTERVAL
    if halvings >= 64:
        return 0
    return INITIAL_REWARD >> halvings   # integer halving = right shift

def max_supply() -> int:
    total, halvings = 0, 0
    while True:
        reward = INITIAL_REWARD >> halvings
        if reward == 0:
            break
        total += reward * HALVING_INTERVAL
        halvings += 1
    return total

def format_amount(blox: int) -> str:
    whole, frac = divmod(blox, COIN)
    return f"{whole}.{frac:08d} {TICKER}"
```

## block.py — the block, with the header split out

A design decision that pays off many chapters later: the **header is a separate
struct from the body**. Fork choice and light clients need to hash and ship
*headers alone*, without the transactions. And `height` is stored explicitly so
two competing chains can be compared without walking either one to genesis.

```python
from dataclasses import dataclass, field
from .tx import Transaction

@dataclass
class BlockHeader:
    version: int
    prev_hash: bytes     # links to the previous block — the "chain"
    merkle_root: bytes   # one fingerprint of all txs in the body
    timestamp: int
    bits: int            # difficulty target, compact form
    nonce: int

@dataclass
class Block:
    header: BlockHeader
    height: int
    transactions: list[Transaction] = field(default_factory=list)
```

## tx.py — the transaction types (UTXO model)

There are **no account balances** anywhere. A coin is an *output*; spending means
*consuming* previous outputs and creating new ones. Note the key design seam: the
output stores its lock as a **field** (`pub_key_hash`), not as hard-coded logic —
so a real Script engine can slot in later without a rewrite.

```python
@dataclass
class TxOutput:
    value: int           # amount in blox
    pub_key_hash: bytes  # the lock (a real script engine slots in here later)

@dataclass
class TxInput:
    txid: bytes          # which tx holds the output we're spending
    out_index: int       # which output of that tx
    signature: bytes = b""
    pub_key: bytes = b""

@dataclass
class Transaction:
    id: bytes = b""
    inputs: list[TxInput] = field(default_factory=list)
    outputs: list[TxOutput] = field(default_factory=list)

    def is_coinbase(self) -> bool:
        # one input referencing no real output (empty txid, out_index == -1)
        return (len(self.inputs) == 1
                and len(self.inputs[0].txid) == 0
                and self.inputs[0].out_index == -1)
```

## Learner questions

**Q: How does a currency get a *value*? Can I just set BlockCoin's price?**
No — a coin only has a price when there's a **market** (people trading it) and
**demand**. The number in `coin.py` is just a supply rule; value comes from
utility + scarcity + belief, discovered on an exchange. A learning chain like
BlockCoin has zero market value, and that's correct. (See Chapter 3's questions
for the full story on how ETH/SOL got theirs.)

**Q: Why store money as integers, not floats?**
Floating-point can't represent most decimals exactly (`0.1 + 0.2 != 0.3`). In a
ledger that rounding *is money* — it must be exact. So everything is an integer
count of the smallest unit, and we format to a decimal string only for humans.

## Checkpoint

`max_supply()` prints **999.99999890 BLC**, not a clean 1000 — integer flooring in
the halving tail. That's not a bug; Bitcoin has the exact same quirk (it caps near
20,999,999.98, not 21,000,000). Run `python -m minichain.coin` and confirm the
reward halves 50 → 25 → 12.5 at heights 0, 10, 20.
