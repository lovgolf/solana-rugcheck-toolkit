import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rugcheck_toolkit import Thresholds, evaluate  # noqa: E402
from rugcheck_toolkit.checks import non_pool_holders  # noqa: E402

MINT = "M"


def sev(rep, name):
    return next(f.severity for f in rep.findings if f.name == name)


def dex(vol, liq):
    return {"pairs": [{"chainId": "solana", "baseToken": {"address": MINT}, "liquidity": {"usd": liq}, "volume": {"h24": vol}}]}


def rc(creator=0, linked=0, holders=()):
    return {"token": {"supply": 1000}, "creatorBalance": creator,
            "insiderNetworks": [{"currentHolding": linked}] if linked else [],
            "topHolders": [{"address": str(i), "owner": str(i), "pct": p} for i, p in enumerate(holders)]}


class Checks(unittest.TestCase):
    def test_clean_token(self):
        rep = evaluate(MINT, dex(100_000, 100_000), rc(holders=[2, 2, 1]))
        self.assertEqual(sev(rep, "creator_stake"), "ok")
        self.assertEqual(sev(rep, "linked_wallets"), "ok")
        self.assertNotEqual(rep.verdict, "AVOID")

    def test_creator_and_linked_flagged(self):
        rep = evaluate(MINT, dex(100_000, 100_000), rc(creator=100, linked=200, holders=[1]))
        self.assertEqual(sev(rep, "creator_stake"), "bad")
        self.assertEqual(sev(rep, "linked_wallets"), "bad")
        self.assertEqual(rep.verdict, "AVOID")

    def test_wash_trading(self):
        rep = evaluate(MINT, dex(5_000_000, 20_000), rc(holders=[1]))
        self.assertEqual(sev(rep, "volume_vs_liquidity"), "bad")

    def test_low_liquidity(self):
        rep = evaluate(MINT, dex(1000, 2000), rc(holders=[1]))
        self.assertEqual(sev(rep, "liquidity"), "bad")

    def test_missing_data_is_not_safe(self):
        rep = evaluate(MINT, {"_error": "x"}, {"_error": "x"})
        self.assertTrue(all(f.severity == "n/a" for f in rep.findings))
        self.assertEqual(rep.verdict, "CAUTION")

    def test_pools_excluded_from_holders(self):
        r = rc(holders=[60, 5])
        r["markets"] = [{"pubkey": "p", "liquidityAAccount": {"owner": "0"}}]
        self.assertEqual([h["address"] for h in non_pool_holders(r)], ["1"])

    def test_volume_per_trader(self):
        rep = evaluate(MINT, dex(100_000, 100_000), rc(holders=[1]), unique_traders_24h=20)
        self.assertEqual(sev(rep, "volume_per_trader"), "bad")  # $5,000 per trader
        rep = evaluate(MINT, dex(100_000, 100_000), rc(holders=[1]), unique_traders_24h=1000)
        self.assertEqual(sev(rep, "volume_per_trader"), "ok")

    def test_custom_thresholds(self):
        rep = evaluate(MINT, dex(100_000, 100_000), rc(creator=100, holders=[1]), Thresholds(max_creator_pct=50))
        self.assertNotEqual(sev(rep, "creator_stake"), "bad")


if __name__ == "__main__":
    unittest.main()
