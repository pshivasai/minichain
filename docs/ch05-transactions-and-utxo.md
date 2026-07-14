# Chapter 5 — Transactions & the UTXO set

## The idea

The mental leap: **there are no accounts and no balance field anywhere.** Coins
exist only as **unspent transaction outputs (UTXOs)** — locked packets of value
scattered across the chain.

- A `TxOutput` is a coin: an amount locked to a `pub_key_hash`.
- A `TxInput` spends a *whole* previous output by pointing at it (`txid` +
  `out_index`) and unlocking it.
- **Your balance = the sum of unspent outputs locked to you.** Computed by
  scanning the chain, not stored.

Two rules follow: outputs are spent **whole** (send 10 from a 50-coin output →
one output of 10 to them, one **change** output of 40 back to you); and
`sum(inputs) − sum(outputs) = the fee` the miner keeps.

## Part 1 — identity, coinbase, and the UTXO scan

Every transaction needs an `id` (a hash of its contents), and coinbase txs must be
**unique per block** (Bitcoin bakes in the height — BIP34).

```python
# tx.py
class Transaction:
    def hash(self) -> bytes:
        h = hashlib.sha256()
        for i in self.inputs:                       # signature EXCLUDED (malleability)
            h.update(i.txid); h.update(i.out_index.to_bytes(4, "big", signed=True))
            h.update(i.pub_key)
        for o in self.outputs:
            h.update(o.value.to_bytes(8, "big")); h.update(o.pub_key_hash)
        return hashlib.sha256(h.digest()).digest()

def new_coinbase(pub_key_hash, reward, height):
    tx = Transaction(
        inputs=[TxInput(txid=b"", out_index=-1, pub_key=b"coinbase:%d" % height)],
        outputs=[TxOutput(value=reward, pub_key_hash=pub_key_hash)])
    tx.id = tx.hash()
    return tx
```

The **UTXO scan** walks the chain newest→oldest, collecting outputs and skipping
any that a later transaction spent:

```python
# utxo.py
def find_utxos(chain):
    spent, utxos = {}, {}
    for block in chain.iter_blocks():               # newest first
        for tx in block.transactions:
            for idx, out in enumerate(tx.outputs):
                if idx in spent.get(tx.id, set()):
                    continue
                utxos.setdefault(tx.id, {})[idx] = out
            if not tx.is_coinbase():
                for inp in tx.inputs:
                    spent.setdefault(inp.txid, set()).add(inp.out_index)
    return utxos

def balance(chain, pub_key_hash):
    return sum(o.value for outs in find_utxos(chain).values()
               for o in outs.values() if o.pub_key_hash == pub_key_hash)

def find_spendable_outputs(chain, pub_key_hash, amount):
    acc, spendable = 0, {}
    for txid, outs in find_utxos(chain).items():
        for idx, out in outs.items():
            if out.pub_key_hash == pub_key_hash:
                acc += out.value
                spendable.setdefault(txid, []).append(idx)
                if acc >= amount:
                    return acc, spendable
    return acc, spendable
```

## Part 2 — building & signing a spend

Spending proves two things per input (**Check A** + **Check B**), and the
signature commits to the *whole* transaction so nobody can redirect the coins.

```python
# txbuild.py
def _signing_digest(tx, prev_pkhs):        # commits to all inputs + all outputs
    h = hashlib.sha256()
    for inp, pkh in zip(tx.inputs, prev_pkhs):
        h.update(inp.txid); h.update(inp.out_index.to_bytes(4, "big", signed=True))
        h.update(pkh)
    for o in tx.outputs:
        h.update(o.value.to_bytes(8, "big")); h.update(o.pub_key_hash)
    return hashlib.sha256(h.digest()).digest()

def new_transaction(from_wallet, to_address, amount, chain, fee=0):
    pkh = from_wallet.public_key_hash()
    total, spendable = find_spendable_outputs(chain, pkh, amount + fee)
    if total < amount + fee:
        raise ValueError("insufficient funds")
    inputs = [TxInput(txid, idx, pub_key=from_wallet.public_key)
              for txid, idxs in spendable.items() for idx in idxs]
    outputs = [TxOutput(amount, pubkeyhash_from_address(to_address))]
    change = total - amount - fee
    if change > 0:
        outputs.append(TxOutput(change, pkh))            # change back to us
    tx = Transaction(inputs=inputs, outputs=outputs)
    digest = _signing_digest(tx, _prev_pkhs(chain, tx))
    for inp in tx.inputs:
        inp.signature = from_wallet.sign(digest)
    tx.id = tx.hash()
    return tx

def verify_transaction(tx, chain) -> bool:
    if tx.is_coinbase():
        return True
    prev_pkhs = _prev_pkhs(chain, tx)
    digest = _signing_digest(tx, prev_pkhs)
    for inp, locked_pkh in zip(tx.inputs, prev_pkhs):
        if public_key_hash(inp.pub_key) != locked_pkh:      # Check A: right key
            return False
        if not verify(inp.pub_key, digest, inp.signature):  # Check B: right owner
            return False
    return True
```

(The `fee` parameter is introduced properly in Chapter 7.)

## Learner questions

**Q: Why does a spend need `out_index`, not just `txid`?**
Because a transaction has *multiple* outputs. "Spend tx2" is ambiguous — tx2 might
hold both Bob's output (index 0) and Alice's (index 1). A coin is identified by
**two coordinates**: which transaction (`txid`) *and* which output inside it
(`out_index`). Drop the index and you literally can't say which coin you mean.

**Q: Why does the signature commit to the outputs?**
A signed transaction is **public** (broadcast before mining). If the signature
didn't cover the outputs, anyone could grab it, rewrite "10 to Bob" into "50 to
me," and re-broadcast — the signature would still look valid. Committing to all
outputs freezes the recipients and amounts the moment you sign.

**Q: A forged transaction failed Check B, not Check A — why?**
Check A tests the **public key** vs. the lock (untouched by tampering the amount →
still passes). Check B recomputes the digest from the *current* outputs and checks
the signature — a changed amount breaks it. **A verifies the key is right; B
verifies the contents weren't altered.** You need both.

**Q: Where does a test go, and how do I run it — from `main.py`?**
In `tests/test_utxo.py`, run with `python -m tests.test_utxo` from the project
root. Use `Chain.open(":memory:")` — an in-memory SQLite DB that starts fresh each
run, so no files to clean up. A small setup helper (mine N blocks to a wallet)
gives each test a clean world.

## Checkpoint

Mine blocks to a wallet and confirm `balance` equals the sum of rewards (with the
halving reflected). Then have Alice pay Bob 10 BLC: her tx has **1 input, 2
outputs** (payment + change), `verify_transaction` is `True`, and after it's mined
Alice has 40, Bob has 10. Tamper an output after signing → verification `False`.
