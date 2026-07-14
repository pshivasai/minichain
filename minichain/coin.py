"""
coin.py — the identity and monetary policy of BlockCoin (BLC).

This is the ONE place the whole node reads its economic rules from.
Coinbase txs, the mining loop, wallet balances, and RPC all import from here
instead of hardcoding numbers. Change the policy => change it here, nowhere else.

Design note (Bitcoin parallel):
  Bitcoin: 1 BTC = 100_000_000 satoshi. Reward starts at 50 BTC, halves every
  210_000 blocks, total supply caps at ~21M BTC.
  BlockCoin uses the same *shape* with tiny numbers so a halving is visible in
  seconds of mining, and the whole supply is minted in a short run.
"""

# --- Identity -------------------------------------------------------------

NAME = "BlockCoin"
TICKER = "BLC"

# Smallest indivisible unit. All internal amounts are integers of this unit;
# we NEVER store money as a float (floats lose precision — a cardinal sin in
# any ledger). 1 BLC = 100_000_000 blox, mirroring BTC/satoshi.
SUBUNIT_NAME = "blox"
COIN = 100_000_000  # blox per 1 BLC


# --- Monetary policy: capped supply with halving --------------------------

# Initial block reward, expressed in the smallest unit.
INITIAL_REWARD = 50 * COIN

# Blocks between halvings. Bitcoin = 210_000. We use 10 so you can watch the
# reward drop 50 -> 25 -> 12.5 -> ... within a single mining session.
HALVING_INTERVAL = 10


def block_reward(height: int) -> int:
    """Coinbase reward (in blox) for the block at `height`.

    Reward halves every HALVING_INTERVAL blocks and floors to 0 once integer
    division has halved it away — that floor is what makes the supply finite.
    Returns an integer number of blox.
    """
    halvings = height // HALVING_INTERVAL
    # After 64 halvings the reward is 0 for any realistic starting value;
    # bail early so we never shift by a silly amount.
    if halvings >= 64:
        return 0
    return INITIAL_REWARD >> halvings  # integer halving = right shift


def max_supply() -> int:
    """Total blox that will ever exist = sum of every block's reward.

    Geometric series: HALVING_INTERVAL * INITIAL_REWARD * (1 + 1/2 + 1/4 + ...).
    We compute it exactly by summing each halving era's contribution instead of
    trusting the closed form, because integer flooring makes the tail finite.
    """
    total = 0
    halvings = 0
    while True:
        reward = INITIAL_REWARD >> halvings
        if reward == 0:
            break
        total += reward * HALVING_INTERVAL
        halvings += 1
    return total


def format_amount(blox: int) -> str:
    """Render an integer blox amount as a human string, e.g. '50.00000000 BLC'."""
    whole, frac = divmod(blox, COIN)
    return f"{whole}.{frac:08d} {TICKER}"


if __name__ == "__main__":
    # Quick self-check of the monetary policy.
    print(f"{NAME} ({TICKER}) — 1 {TICKER} = {COIN:,} {SUBUNIT_NAME}")
    print(f"Halving every {HALVING_INTERVAL} blocks\n")
    for h in [0, 9, 10, 19, 20, 30]:
        print(f"  height {h:>3}: reward = {format_amount(block_reward(h))}")
    print(f"\nMax supply ever = {format_amount(max_supply())}")
