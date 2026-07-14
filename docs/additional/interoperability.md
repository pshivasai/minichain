# Interoperability & bridges — why crossing chains is hard

Cross-chain interoperability is one of the genuinely hard, still-being-solved
problems in crypto — and bridges are the **single most-hacked thing in the whole
space** (~$2B+ stolen: Ronin $600M, Wormhole $320M, Harmony $100M). It's built
entirely on primitives from the core book: **merkle proofs, state roots,
finality, and light clients.**

## What it is

Every blockchain is an **isolated island**. Bitcoin can't see Ethereum's state; an
Ethereum contract can't natively read Solana; your BlockCoin knows nothing about
any other chain. They share **no consensus, no state, no clock, no trust** — a
contract on chain B only sees chain B's world.

Interoperability = mechanisms to move **assets and messages across these
islands**: "I locked 1 BTC on Bitcoin → mint me 1 wrapped-BTC on Ethereum," or
"chain A proves to chain B that event X happened."

## The one reason it's fundamentally hard

> **A blockchain can only trust what its own validators verify.**

Chain B's nodes run *chain B's* consensus. They have no native way to know what's
true on chain A — to verify A they'd have to run all of A's validation (its
consensus, its whole history). So the core question of all interop is: **how does
chain B learn a fact about chain A in a way it can *trust*, without re-running
chain A?**

That's exactly the SPV / light-client problem (Module 6: prove a tx is in a block
with a merkle proof) — but across two chains with **different consensus and no
shared trust**, which is dramatically harder.

## The spectrum of solutions (trusted → trustless)

| Approach | How B learns A's fact | Trust assumption | Reality |
|---|---|---|---|
| **Trusted / custodial** (WBTC, most bridges) | a company/multisig watches A, signs a mint on B | you trust those signers | easiest — and where the billions got hacked |
| **Light-client / relay** (Cosmos IBC) | B runs a *light client of A* as a contract: verifies A's headers + a merkle proof | only A's + B's consensus | trust-minimized, but expensive & per-chain-pair |
| **Optimistic** | assume the message is true; fraud-proof challenge window | an honest watcher exists | cheaper; slow (like optimistic rollups) |
| **ZK bridges** (the frontier) | a **ZK proof** succinctly proves A's consensus/state to B | math + A's/B's consensus | cheap *and* trustless — why interop + ZK converge |

## Why it's specifically hard

1. **No shared validator set.** B's validators never validated A. Trust must be
   manufactured — a committee (trusted) or by verifying A's consensus (expensive).
2. **Verifying a foreign consensus on-chain is costly.** B must run A's rules
   *inside a smart contract* — A's PoW difficulty, or A's whole PoS validator set's
   signatures, every block. Lots of gas, different per chain.
3. **Finality mismatch (the Module 9 thread, now scarier).** If A has
   *probabilistic* finality (Bitcoin — reorgs possible) and B mints wrapped-BTC
   after 1 confirmation, then A reorgs — the lock vanishes but the wrapped tokens
   exist → free money, drained bridge. "When is A's event final *enough*?" is hard
   and per-chain.
4. **No shared clock → atomicity.** A cross-chain action is two-sided (lock on A,
   mint on B). No global transaction spans both, so you can get stuck half-done.
5. **Heterogeneity.** Different crypto (secp256k1 / BLS / ed25519), state models
   (UTXO / account), VMs. A bridge must speak both dialects.
6. **Relayer liveness.** Someone must actually carry the proof from A to B; needs
   incentives, can't rely on one party.
7. **Concentrated value = prime target.** Bridges lock enormous funds, so one bug
   is catastrophic — hence the hack record.

## Concrete example: wrapped BTC on Ethereum

- **Trusted (WBTC, what runs):** send BTC to a custodian (BitGo); they mint WBTC
  (ERC-20) on Ethereum. Burn WBTC → they release BTC. You trust the custodian.
- **Trustless (very hard):** an Ethereum contract that verifies Bitcoin block
  headers (the PoW) and accepts a merkle proof that your BTC is locked. Existed
  (BTC Relay), mostly dead — verifying Bitcoin's PoW + reorgs inside the EVM is too
  expensive. This is the gap ZK is filling.

## The essence, in your own primitives

A trust-minimized bridge is your Module-6 SPV check, cross-chain:

```python
# chain B holds a "light client of A": the A headers it has verified.
def bridge_accept(event_tx, merkle_proof, a_block_header):
    # 1. does B's light client trust this A header? (verified A's consensus/PoW)
    if a_block_header not in light_client_of_A.accepted_headers:
        return False
    # 2. finality: is this A header buried deep enough that a reorg won't undo it?
    if light_client_of_A.confirmations(a_block_header) < SAFE_DEPTH:
        return False
    # 3. is the lock event actually in that A block?  (your verify_proof!)
    return verify_proof(event_tx.id, merkle_proof, a_block_header.merkle_root)
```

Steps 1–2 (verifying A's consensus and judging A's finality *inside* B) are the
hard parts; step 3 you already built. A **ZK bridge** replaces steps 1–2 with
"verify one succinct proof."

## Why it's hot research now

- The world went **multi-chain / multi-L2** — value is fragmented across dozens of
  chains that must talk, so interop is existential.
- **ZK proofs make trustless bridges feasible and cheap** — proving A's
  consensus/state to B in a tiny proof (Succinct, Polyhedra, zkIBC). Interop is one
  of the killer apps of ZK.
- Adjacent: messaging protocols (**LayerZero, CCIP, Hyperlane, IBC**) and **shared
  security / restaking** (EigenLayer) to lend small chains borrowed trust.

## The one-liner

> Interop is hard because **a chain can only trust what it verifies, and verifying
> another chain — its consensus *and* its finality — is expensive and different for
> every chain.** Trusted bridges dodge this by trusting a committee (and get
> hacked); trustless bridges do it honestly (and are costly); **ZK bridges** are
> the frontier because they make honest verification cheap.
