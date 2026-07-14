# Account model vs. UTXO

## The idea

You built a **UTXO** chain (Bitcoin's model). Ethereum uses the **account model**.
Understanding the difference is the biggest single step toward understanding
Ethereum, smart contracts, and rollups.

| | **UTXO** (you built) | **Account** (Ethereum) |
|---|---|---|
| State | a *set of unspent outputs* | a *map*: `address → {balance, nonce}` |
| Balance | **computed** by scanning | **stored**, read instantly |
| A transaction | inputs + outputs (+ change) | `from, to, amount, nonce, signature` |
| Spend 10 of 50 | consume 50, output 10 + 40 change | balance `50 → 40`, no change |
| Replay protection | free (an output spends once) | needs a **nonce** |
| Best at | privacy, parallelism | programmable state (contracts) |

**The nonce:** in UTXO, a spent output is gone, so a tx can't be replayed. In the
account model, "send 10 from A to B" could be re-submitted — so each account has a
counter (nonce); a tx names its nonce and is accepted only if it's the next
expected one. Replay protection + ordering in one.

**Why Ethereum chose accounts:** a smart contract *is* an account with `code` +
`storage`. UTXO has no natural "global state to update"; the account map is that
state, and the EVM operates on it. Ethereum's header carries a **`state_root`** —
a hash of the whole account map — which is what rollups commit to.

## The code — `account.py`

```python
@dataclass
class AccountTx:
    sender_pubkey: bytes    # identifies AND verifies the sender
    to: bytes               # recipient's 20-byte account id
    amount: int
    nonce: int
    signature: bytes = b""
    def signing_bytes(self):                      # signed: everything but the sig
        h = hashlib.sha256()
        h.update(self.sender_pubkey); h.update(self.to)
        h.update(self.amount.to_bytes(8, "big")); h.update(self.nonce.to_bytes(8, "big"))
        return h.digest()

class AccountState:
    def __init__(self): self.accounts = {}
    def _acct(self, a): return self.accounts.setdefault(a, {"balance": 0, "nonce": 0})
    def balance(self, a): return self.accounts.get(a, {"balance": 0})["balance"]
    def credit(self, a, amt): self._acct(a)["balance"] += amt

    def apply(self, tx):
        sender = public_key_hash(tx.sender_pubkey)
        acct = self._acct(sender)
        if not verify(tx.sender_pubkey, tx.signing_bytes(), tx.signature):
            raise ValueError("bad signature")
        if tx.nonce != acct["nonce"]:                       # replay protection
            raise ValueError("bad nonce")
        if acct["balance"] < tx.amount:
            raise ValueError("insufficient funds")
        acct["balance"] -= tx.amount                        # the whole "spend": two edits
        self._acct(tx.to)["balance"] += tx.amount
        acct["nonce"] += 1

    def state_root(self):                                   # one hash of the whole map
        h = hashlib.sha256()
        for addr in sorted(self.accounts):
            a = self.accounts[addr]
            h.update(addr); h.update(a["balance"].to_bytes(16, "big"))
            h.update(a["nonce"].to_bytes(8, "big"))
        return h.digest()
```

## Learner questions

**Q: Is the EVM like a node?**
No — it's a *part* of every node. A **node** is the whole program (networking,
mempool, storage, validation). The **EVM** is the component *inside* it that
executes contract code — the "CPU." Every node runs an identical EVM so they all
compute the same new state (determinism → consensus). Your `apply()` here is a
tiny fixed version of what the EVM generalizes into a full programmable machine.

**Q: Why does "code" exist here?**
Bitcoin/UTXO has essentially one operation: transfer coins. You can't express
"hold until a date," "run an auction," "a lending pool." Ethereum lets an account
carry **arbitrary code** that runs when called — programmable money. It's the full
generalization of the `TxOutput` lock-as-a-field seam (Bitcoin Script is the small
half-step; the EVM is the whole thing).

**Q: Is `storage` like the kv DB we used to store txs?**
Half right. There are two levels: (1) the **node's physical DB** (your SQLite,
LevelDB) — where bytes land on disk, not part of the protocol's meaning; (2)
**contract storage** — a per-contract key→value map that the code reads/writes and
that `state_root` commits to. It *is* a kv map, but a *logical, consensus-relevant*
one owned by each contract, not the node's private disk. Also distinguish
**history** (the blocks) from **current state** (balances/storage, derived by
executing the blocks) — exactly like blocks vs. the UTXO set.

**Q: Why does the account model need a nonce but UTXO doesn't?**
Because a UTXO can be spent only once (natural replay protection), but account
balances are reusable, so a signed transfer could be replayed. The nonce is the
per-account counter that stops that and orders your transactions.

## Checkpoint

Credit Alice 100. Transfer 30 to Bob (nonce 0) → balances 70/30, Alice's nonce
becomes 1, and `state_root` changes. Re-submit the *same* signed tx → rejected
(nonce mismatch = replay protection). Tamper the amount after signing → rejected
(bad signature).
