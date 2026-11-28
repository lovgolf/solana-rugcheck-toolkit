"""Runs the scorer on two hand-made, offline examples (no network). Run: python examples/sample_report.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rugcheck_toolkit import evaluate  # noqa: E402

MINT = "ExampleMint1111111111111111111111111111111"


def make(supply, creator, linked, volume, liquidity):
    rc = {"token": {"supply": supply}, "creatorBalance": creator,
          "insiderNetworks": [{"currentHolding": linked}],
          "topHolders": [{"address": "a", "owner": "a", "pct": 4.0}, {"address": "b", "owner": "b", "pct": 3.0}]}
    dex = {"pairs": [{"chainId": "solana", "baseToken": {"address": MINT},
                      "liquidity": {"usd": liquidity}, "volume": {"h24": volume}}]}
    return dex, rc


for label, args in {"healthy-looking": (1_000_000, 10_000, 20_000, 200_000, 150_000),
                    "scam-looking": (1_000_000, 200_000, 300_000, 9_000_000, 20_000)}.items():
    dex, rc = make(*args)
    rep = evaluate(MINT, dex, rc)
    print(f"== {label}: {rep.verdict} (score {rep.score}/100)")
    for f in rep.findings:
        print(f"   {f.severity:<5} {f.name:<20} {f.detail}")
