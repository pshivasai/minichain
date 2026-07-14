# Additional material — beyond the core chain

The core book (Chapters 0–9) builds a complete Bitcoin-style Layer-1. This folder
covers everything built *after* that: how the outside world talks to a node, the
state model that makes smart contracts possible, and how Layer-2 rollups scale it
— i.e. the bridge from "how Bitcoin works" to "how Ethereum and L2s work."

Read the core book first; these assume it.

## Contents

### Built modules

| Doc | Topic | You build |
|---|---|---|
| [Running the app](../getting-started.md) | the face of the project | `main.py` + `app.py` — actually *use* BlockCoin |
| [RPC / API](rpc-api.md) | the node's public control panel | a JSON-RPC/HTTP server you call with `curl` |
| [Account model vs UTXO](account-model.md) | Ethereum's state model | an account ledger with balances + nonces |
| [Rollups](rollups.md) | the scaling frontier (L2) | a toy sequencer + verifier |

### Discussion topics (no new code)

| Doc | Question it answers |
|---|---|
| [Why Python for learning, Go/Rust in production](language-choice.md) | why isn't Python used for real nodes? why did Rust become dominant? |
| [Uniswap & AMMs](uniswap-and-defi.md) | what is Uniswap, and how does a market work with no order book? |
| [Transaction privacy](transaction-privacy.md) | does a transaction store your IP address? |
| [Interoperability & bridges](interoperability.md) | why is cross-chain so hard, and why do bridges keep getting hacked? |

## The through-line

```
UTXO L1 (core book)   →   RPC (talk to it)   →   account model (Ethereum's state)
                                                          │
                                                          ▼
                                              rollups (execute off-chain,
                                              post the state root to L1)
```

Each doc follows the book's rhythm: **idea → code → learner questions →
checkpoint.** Source lives in `../../minichain/`; tests in `../../tests/`.
