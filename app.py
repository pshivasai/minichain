"""
app.py — a single-node BlockCoin wallet + miner, from the command line.

This is the "application" layer: a normal person using the chain on one machine.
State is persisted between runs — the chain in an SQLite file, your wallet's
private key in a PEM file — so each command is a fresh process that picks up where
you left off.

    python app.py address                      show your wallet address
    python app.py mine                         mine a block (reward -> you)
    python app.py send <address> <BLC> [fee]   pay someone (mined immediately)
    python app.py balance [address]            show a balance (default: yours)
    python app.py print                        print the chain, tip -> genesis

(For the multi-machine networked version, use `python -m minichain.netnode`.)
"""

import os
import sys
from decimal import Decimal

from minichain import coin
from minichain.mempool import Mempool, mine_block
from minichain.chain import Chain
from minichain.serialize import hash_hex
from minichain.txbuild import new_transaction, pubkeyhash_from_address
from minichain.utxo import balance
from minichain.wallet import Wallet, is_valid_address

CHAIN_DB = "blockchain.db"
WALLET_FILE = "wallet.pem"


def _to_blox(amount_blc: str) -> int:
    """'12.5' BLC -> integer blox, without floating-point error."""
    return int(Decimal(amount_blc) * coin.COIN)


def _load_or_create_wallet() -> Wallet:
    if os.path.exists(WALLET_FILE):
        return Wallet.load(WALLET_FILE)
    w = Wallet.new()
    w.save(WALLET_FILE)
    print(f"(created a new wallet -> {WALLET_FILE})")
    return w


def cmd_address(chain, wallet, args):
    print(wallet.address())


def cmd_balance(chain, wallet, args):
    addr = args[0] if args else wallet.address()
    if not is_valid_address(addr):
        print("invalid address")
        return
    pkh = pubkeyhash_from_address(addr)
    print(coin.format_amount(balance(chain, pkh)))


def cmd_mine(chain, wallet, args):
    block = mine_block(chain, Mempool(), wallet)   # empty pool -> just the reward
    print(f"mined block {block.height}  ({hash_hex(block)[:16]}...)")
    print(f"balance now: {coin.format_amount(balance(chain, wallet.public_key_hash()))}")


def cmd_send(chain, wallet, args):
    if len(args) < 2:
        print("usage: send <address> <amount_BLC> [fee_BLC]")
        return
    to, amount = args[0], _to_blox(args[1])
    fee = _to_blox(args[2]) if len(args) > 2 else 0
    if not is_valid_address(to):
        print("invalid recipient address")
        return
    try:
        tx = new_transaction(wallet, to, amount, chain, fee)
    except ValueError as e:
        print(e)                                    # e.g. insufficient funds
        return
    pool = Mempool()
    pool.add(tx, chain)
    block = mine_block(chain, pool, wallet)         # single node: mine it right away
    print(f"sent {args[1]} BLC to {to}")
    print(f"confirmed in block {block.height}; "
          f"your balance now {coin.format_amount(balance(chain, wallet.public_key_hash()))}")


def cmd_print(chain, wallet, args):
    for b in chain.iter_blocks():
        print(f"height {b.height:>4}  {hash_hex(b)[:16]}...  "
              f"txs={len(b.transactions)}  prev={b.header.prev_hash.hex()[:12] or '(genesis)'}")


COMMANDS = {
    "address": cmd_address,
    "balance": cmd_balance,
    "mine": cmd_mine,
    "send": cmd_send,
    "print": cmd_print,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        return
    chain = Chain.open(CHAIN_DB)                     # persistent chain file
    wallet = _load_or_create_wallet()               # persistent key file
    COMMANDS[sys.argv[1]](chain, wallet, sys.argv[2:])


if __name__ == "__main__":
    main()
