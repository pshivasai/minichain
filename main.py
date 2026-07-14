"""
main.py — the front door.

A friendly launcher that introduces BlockCoin and points you at the two ways to
actually use it: the single-node wallet/miner (app.py) and the networked node
(minichain.netnode). Run it with:  python main.py
"""

import os

from minichain import coin

CHAIN_DB = "blockchain.db"


def _bar():
    print("=" * 60)


def main() -> None:
    _bar()
    print(f"  {coin.NAME} ({coin.TICKER}) — a blockchain built from scratch")
    _bar()

    print(f"\n  1 {coin.TICKER} = {coin.COIN:,} {coin.SUBUNIT_NAME}")
    print(f"  block reward: {coin.format_amount(coin.block_reward(0))}, "
          f"halving every {coin.HALVING_INTERVAL} blocks")
    print(f"  max supply:   {coin.format_amount(coin.max_supply())}")

    # If a local chain exists, show where it's at.
    if os.path.exists(CHAIN_DB):
        from minichain.chain import Chain
        chain = Chain.open(CHAIN_DB)
        tip = chain.get_block(chain.last_hash())
        print(f"\n  local chain:  height {tip.height} "
              f"(db: {CHAIN_DB})")
    else:
        print(f"\n  local chain:  none yet (a '{CHAIN_DB}' appears once you mine)")

    print("\n  ── use it (single node) ──────────────────────────────")
    print("    python app.py address                 your wallet address")
    print("    python app.py mine                    mine a block")
    print("    python app.py send <address> 10 1     pay 10 BLC (+1 fee)")
    print("    python app.py balance [address]       check a balance")
    print("    python app.py print                   print the chain")

    print("\n  ── network it (multiple machines) ────────────────────")
    print("    python -m minichain.netnode 9001")
    print("    python -m minichain.netnode 9002 <ip> 9001")

    print("\n  ── learn / verify ────────────────────────────────────")
    print("    docs/README.md                        the BlockCoin book")
    print("    python -m tests.test_wallet           run a test suite")
    print()


if __name__ == "__main__":
    main()
