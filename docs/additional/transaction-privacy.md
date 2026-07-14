# Transaction privacy — does a tx store your IP?

A common question: when you make a transaction, does the blockchain record which
IP address (which machine) it came from? **No** — and the *why* explains why
blockchains are "pseudonymous, not anonymous."

## What a transaction actually stores

Look at minichain's `Transaction`: inputs, outputs, signatures, public keys.
**There is no IP field, no device id, no origin metadata of any kind.** The chain
records the *financial* content ("these coins moved to these addresses, here's the
proof"), never the *network* origin. Every node stores the identical transaction.
So anyone reading the chain — forever — sees **addresses and amounts, not IPs.**

## But the network layer sees your IP (briefly)

The *transaction* has no IP, but **broadcasting** it does involve one:

- When your node gossips a tx to peers (Module 8), it opens a TCP connection, and
  the peer sees the IP that sent it (in `netnode`, `writer.get_extra_info(
  'peername')`).
- A well-connected observer (a "spy node" peered with thousands of nodes) can
  watch *which IP first announced* a tx and guess its origin.

Crucially, **this is transient network metadata — never written into a block.** It
exists only during propagation, seen only by directly-connected peers, and is not
part of consensus or storage.

## Pseudonymous ≠ anonymous

- **On-chain:** addresses aren't your name, but they're public and linkable by
  chain analysis (spending patterns, exchange KYC).
- **Off-chain:** a network observer can sometimes tie the *first IP to announce* a
  tx to a person.

Neither is *in* the transaction, but together they can deanonymize. Mitigations:

- **Tor / VPN** — peers see a Tor exit, not your real IP.
- **Dandelion++** — a propagation scheme that relays a new tx through a random
  single-path "stem" before broadcasting widely, so the loud origin isn't the true
  one.

## The one-liner

> The transaction stores **no IP** — only addresses, amounts, and signatures,
> replicated identically on every node. Your IP is briefly visible to the *peers
> you gossip to* (network layer), never recorded on-chain. That gap is why
> blockchains are pseudonymous, and why privacy-conscious users route their node
> through Tor.
