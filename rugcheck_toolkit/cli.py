"""Command line: rugcheck-toolkit <MINT> [--json]. Read-only: fetches public data and prints a report."""
import argparse
import json
import sys

from .checks import evaluate
from .sources import fetch_dexscreener, fetch_rugcheck

ICON = {"ok": "[ ok ]", "warn": "[warn]", "bad": "[BAD ]", "n/a": "[ n/a]"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rugcheck-toolkit", description="Read-only scam-sign check for a Solana token.")
    ap.add_argument("mint", help="token mint address")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = ap.parse_args(argv)
    rep = evaluate(args.mint, fetch_dexscreener(args.mint), fetch_rugcheck(args.mint))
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
