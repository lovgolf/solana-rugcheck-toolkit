"""Command line: rugcheck-toolkit <MINT> [--json]. Read-only: fetches public data and prints a report."""
import argparse
import json
import sys

from .checks import evaluate
from .sources import fetch_dexscreener, fetch_mint_account, fetch_rugcheck

CLASSIC = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"

ICON = {"ok": "[ ok ]", "warn": "[warn]", "bad": "[BAD ]", "n/a": "[ n/a]"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rugcheck-toolkit", description="Read-only scam-sign check for a Solana token.")
    ap.add_argument("mint", help="token mint address")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--no-rpc", action="store_true", help="do not call the public Solana RPC")
    ap.add_argument("--no-safety", action="store_true",
                    help="skip the mint/freeze authority, transfer fee, extension and LP-lock checks")
    args = ap.parse_args(argv)
    rc = fetch_rugcheck(args.mint)
    acct = None
    if not args.no_rpc and not args.no_safety and ("_error" in rc or rc.get("tokenProgram") != CLASSIC):
        acct = fetch_mint_account(args.mint)  # Token-2022 extensions, or fallback when RugCheck fails
    rep = evaluate(args.mint, fetch_dexscreener(args.mint), rc, mint_acct=acct, safety_checks=not args.no_safety)
    if args.json:
        print(json.dumps(rep.to_dict(), indent=2))
    else:
        print(f"Token {rep.mint}\nVerdict: {rep.verdict}   (flag score {rep.score}/100)\n")
        for f in rep.findings:
            print(f"{ICON[f.severity]} {f.name:<20} {f.detail}")
        print("\nNot financial advice. 'No red flags' does not mean safe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
