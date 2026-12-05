import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rugcheck_toolkit import evaluate, safety_findings  # noqa: E402

CLASSIC = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"


def rc(mint_auth=None, freeze=None, fee=0, locked=100):
    return {"tokenProgram": CLASSIC, "token": {"supply": 1000, "isInitialized": True,
                                               "mintAuthority": mint_auth, "freezeAuthority": freeze},
            "transferFee": {"pct": fee, "authority": None},
            "markets": [{"pubkey": "p", "mintLP": "LP", "lp": {"baseUSD": 500, "quoteUSD": 500, "lpLockedPct": locked}}]}


def sev(findings, name):
    return next(f.severity for f in findings if f.name == name)


class Safety(unittest.TestCase):
    def test_clean(self):
        f = safety_findings(rc())
        for name in ("mint_authority", "freeze_authority", "transfer_fee", "token_extensions", "lp_locked"):
            self.assertEqual(sev(f, name), "ok", name)

    def test_red_flags_map_to_bad(self):
        f = safety_findings(rc(mint_auth="A", freeze="F", fee=10, locked=0))
        self.assertEqual(sev(f, "mint_authority"), "warn")
        self.assertEqual(sev(f, "freeze_authority"), "bad")
        self.assertEqual(sev(f, "transfer_fee"), "bad")
        self.assertEqual(sev(f, "lp_locked"), "bad")

    def test_rpc_fallback_and_extensions(self):
        acct = {"program": "spl-token-2022", "info": {"mintAuthority": None, "freezeAuthority": None, "extensions": [
            {"extension": "permanentDelegate", "state": {"delegate": "D"}}]}}
        f = safety_findings({"_error": "down"}, acct)
        self.assertEqual(sev(f, "mint_authority"), "ok")
        self.assertEqual(sev(f, "token_extensions"), "bad")

    def test_evaluate_includes_and_can_skip(self):
        rep = evaluate("M", {}, rc(freeze="F"))
        self.assertEqual(rep.verdict, "AVOID")
        names = {f.name for f in evaluate("M", {}, rc(freeze="F"), safety_checks=False).findings}
        self.assertNotIn("freeze_authority", names)


if __name__ == "__main__":
    unittest.main()
