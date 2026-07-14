# Uniswap & AMMs — a market with no order book

Once you understand "a contract = code + storage," Uniswap is genuinely simple —
and it's the purest example of a smart contract replacing a whole company.

## What it is

**Uniswap is a decentralized exchange (DEX): a smart contract on Ethereum that
lets anyone swap one token for another — no company, no order book, no signup.**
You trade directly from your own wallet against a pool of coins held by a
contract.

## What's different from a normal exchange

A normal exchange (Coinbase, a stock market) uses an **order book**: buyers post
bids, sellers post asks, a matching engine pairs them — which needs a company
running servers and holding your funds.

Uniswap has none of that. There are no orders to match. Instead there's a
**liquidity pool** — a contract holding two tokens (say ETH and USDC) — and you
trade *against the pool*, at a price set by a formula. This is an **AMM
(Automated Market Maker)**.

## The formula: `x · y = k`

The pool keeps the **product** of its two reserves constant.

- Pool holds **100 ETH** and **200,000 USDC** → `k = 100 × 200,000 = 20,000,000`.
- Current price = `200,000 / 100 = 2,000 USDC per ETH`.

Buy **1 ETH** (keep `k` constant):

- ETH reserve → **99**, so USDC must become `20,000,000 / 99 ≈ 202,020`.
- You paid `202,020 − 200,000 ≈ 2,020 USDC` for 1 ETH.
- New price = `202,020 / 99 ≈ 2,041` — **price rose**, because ETH got scarcer.

That's the whole trick: **buying pushes price up, selling pushes it down,
automatically, with no order book.** Bigger trades move price more — that's
**slippage**.

## It's literally a contract with reserves in storage

The reserves live in the contract's **storage**; the swap is the **code**:

```python
# the heart of a Uniswap pool
def swap_usdc_for_eth(usdc_in):
    k = eth_reserve * usdc_reserve          # must stay constant
    new_usdc = usdc_reserve + usdc_in
    new_eth  = k / new_usdc
    eth_out  = eth_reserve - new_eth        # what the trader receives
    eth_reserve, usdc_reserve = new_eth, new_usdc   # update storage
    return eth_out
```

Every node runs this in the EVM; the reserves update in state; the `state_root`
changes. (Real Uniswap adds a 0.3% fee and integer-math safety, but this is the
core.)

## Who fills the pool? Liquidity providers

The coins come from **liquidity providers (LPs)** — anyone who deposits *both*
tokens. In return they earn a **0.3% fee** on every trade through the pool. That
fee is the incentive to supply liquidity.

## Why this matters

This closes the "how does my coin get a market price?" loop. To give a new token a
price you: deploy an **ERC-20**, then **seed a Uniswap pool** — e.g.
`1,000,000 YOURCOIN + 5 ETH`, which makes each coin worth
`5 ETH / 1,000,000 = 0.000005 ETH` instantly, permissionlessly, in ~10 minutes.
The *mechanism* is just this contract; whether anyone *wants* the token is the
hard part.

## The one-liner

> **Uniswap replaced "match buyers with sellers" with "trade against a pool priced
> by `x·y=k`."** Because it's a smart contract it's permissionless (anyone trades
> or creates a pool), non-custodial (coins stay in your wallet until the swap), and
> unstoppable (no company to shut down). It's "code + storage" doing what an
> exchange company used to do.
