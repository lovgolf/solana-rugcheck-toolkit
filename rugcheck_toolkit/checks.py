"""Pure scoring functions. No network access here, so everything is easy to test.

Each check returns a Finding with a severity:
  ok   - nothing worrying seen
  warn - worth a closer look
  bad  - a classic scam sign
  n/a  - the data needed was not available (this is NOT the same as safe)

The default thresholds are conservative starting points, not tuned or proven numbers. Change them to taste.
"""
from dataclasses import dataclass, field, asdict
from typing import List, Optional

from . import safety
from .sources import best_pair

_LEVEL = {"ok": "ok", "warn": "warn", "risk": "bad", "n/a": "n/a"}


@dataclass
class Thresholds:
    max_linked_wallets_pct: float = 10.0   # share of supply held by RugCheck "insider networks"
    max_creator_pct: float = 5.0           # share of supply still held by the creator wallet
    max_top1_pct: float = 10.0             # largest single non-pool holder
    max_top10_pct: float = 40.0            # ten largest non-pool holders together
    max_volume_to_liquidity: float = 40.0  # 24h volume / pool liquidity; very high suggests wash trading
    min_liquidity_usd: float = 10_000.0
    max_volume_per_trader_usd: float = 1500.0  # 24h volume / unique traders (needs unique trader data)
    max_trades_per_trader: float = 8.0


@dataclass
class Finding:
    name: str
    severity: str  # ok | warn | bad | n/a
    detail: str
    value: Optional[float] = None


@dataclass
class Report:
    mint: str
    findings: List[Finding] = field(default_factory=list)

    @property
    def score(self) -> int:
        """0 (nothing flagged) to 100 (everything flagged). A rough summary only, not a safety guarantee."""
        checked = [f for f in self.findings if f.severity != "n/a"]
        if not checked:
            return 0
        pts = sum({"ok": 0, "warn": 0.5, "bad": 1}[f.severity] for f in checked)
        return round(100 * pts / len(checked))

    @property
    def verdict(self) -> str:
        if any(f.severity == "bad" for f in self.findings):
            return "AVOID"
        # One missing optional check (e.g. unique-trader data) is fine; several missing checks means we are guessing.
        missing = sum(f.severity == "n/a" for f in self.findings)
        if any(f.severity == "warn" for f in self.findings) or missing >= 3:
            return "CAUTION"
        return "NO RED FLAGS FOUND"

    def to_dict(self) -> dict:
        return {"mint": self.mint, "score": self.score, "verdict": self.verdict,
                "findings": [asdict(f) for f in self.findings]}


def _f(x, default=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def non_pool_holders(rc: dict) -> list:
    """RugCheck top holders minus liquidity pools and known exchange/program accounts."""
    exclude = set((rc.get("knownAccounts") or {}).keys())
    for m in rc.get("markets") or []:
        exclude.add(m.get("pubkey"))
        for side in ("liquidityAAccount", "liquidityBAccount"):
            exclude.add((m.get(side) or {}).get("owner"))
    exclude.discard(None)
    return [h for h in (rc.get("topHolders") or [])
            if h.get("owner") not in exclude and h.get("address") not in exclude]


def check_linked_wallets(rc: dict, t: Thresholds) -> Finding:
    if not rc or "_error" in rc:
        return Finding("linked_wallets", "n/a", "RugCheck report unavailable")
    supply = _f((rc.get("token") or {}).get("supply"))
    nets = rc.get("insiderNetworks") or []
    if not supply:
        return Finding("linked_wallets", "n/a", "token supply unknown")
    pct = 100 * sum(_f(n.get("currentHolding")) for n in nets) / supply
    sev = "bad" if pct > t.max_linked_wallets_pct else ("warn" if pct > t.max_linked_wallets_pct / 2 else "ok")
    return Finding("linked_wallets", sev,
                   f"{len(nets)} linked-wallet network(s) hold {pct:.1f}% of supply (limit {t.max_linked_wallets_pct:.0f}%)",
                   round(pct, 2))


def check_creator(rc: dict, t: Thresholds) -> Finding:
    if not rc or "_error" in rc:
        return Finding("creator_stake", "n/a", "RugCheck report unavailable")
    supply = _f((rc.get("token") or {}).get("supply"))
    if not supply:
        return Finding("creator_stake", "n/a", "token supply unknown")
    pct = 100 * _f(rc.get("creatorBalance")) / supply
    sev = "bad" if pct > t.max_creator_pct else ("warn" if pct > t.max_creator_pct / 2 else "ok")
    return Finding("creator_stake", sev, f"creator wallet holds {pct:.1f}% of supply (limit {t.max_creator_pct:.0f}%)",
                   round(pct, 2))


def check_top_holders(rc: dict, t: Thresholds) -> List[Finding]:
    if not rc or "_error" in rc or not rc.get("topHolders"):
        return [Finding("top_holder", "n/a", "holder data unavailable"),
                Finding("top10_holders", "n/a", "holder data unavailable")]
    holders = non_pool_holders(rc)
    pcts = sorted((_f(h.get("pct")) for h in holders), reverse=True)
    top1 = pcts[0] if pcts else 0.0
    top10 = sum(pcts[:10])
    s1 = "bad" if top1 > t.max_top1_pct else ("warn" if top1 > t.max_top1_pct / 2 else "ok")
    s10 = "bad" if top10 > t.max_top10_pct else ("warn" if top10 > t.max_top10_pct * 0.75 else "ok")
    return [Finding("top_holder", s1, f"largest non-pool holder owns {top1:.1f}% (limit {t.max_top1_pct:.0f}%)", round(top1, 2)),
            Finding("top10_holders", s10, f"top 10 non-pool holders own {top10:.1f}% (limit {t.max_top10_pct:.0f}%)", round(top10, 2))]


def check_wash_trading(pair: Optional[dict], t: Thresholds, unique_traders_24h: Optional[int] = None) -> List[Finding]:
    if not pair:
        return [Finding("volume_vs_liquidity", "n/a", "no DexScreener pair found"),
                Finding("liquidity", "n/a", "no DexScreener pair found"),
                Finding("volume_per_trader", "n/a", "no DexScreener pair found")]
    liq = _f((pair.get("liquidity") or {}).get("usd"))
    vol = _f((pair.get("volume") or {}).get("h24"))
    out = []
    if liq <= 0:
        out.append(Finding("volume_vs_liquidity", "n/a", "liquidity unknown"))
        out.append(Finding("liquidity", "bad", "pool reports no liquidity", 0.0))
    else:
        ratio = vol / liq
        sev = "bad" if ratio > t.max_volume_to_liquidity else ("warn" if ratio > t.max_volume_to_liquidity / 2 else "ok")
        out.append(Finding("volume_vs_liquidity", sev,
                           f"24h volume is {ratio:.1f}x pool liquidity (limit {t.max_volume_to_liquidity:.0f}x)", round(ratio, 2)))
        sev = "bad" if liq < t.min_liquidity_usd else "ok"
        out.append(Finding("liquidity", sev, f"pool liquidity ${liq:,.0f} (minimum ${t.min_liquidity_usd:,.0f})", round(liq, 0)))
    # DexScreener gives buy/sell counts but not unique traders, so the caller can pass unique_traders_24h
    # from another source (for example GeckoTerminal buyers + sellers). Without it, this check says n/a.
    uniq = _f(unique_traders_24h)
    if uniq > 0:
        txns = pair.get("txns", {}).get("h24", {})
        n = _f(txns.get("buys")) + _f(txns.get("sells"))
        vpt, tpt = vol / uniq, n / uniq
        bad = vpt > t.max_volume_per_trader_usd or tpt > t.max_trades_per_trader
        out.append(Finding("volume_per_trader", "bad" if bad else "ok",
                           f"${vpt:,.0f} volume and {tpt:.1f} trades per unique trader (limits ${t.max_volume_per_trader_usd:,.0f} / {t.max_trades_per_trader:.0f})",
                           round(vpt, 1)))
    else:
        out.append(Finding("volume_per_trader", "n/a", "unique-trader data not provided (DexScreener does not expose it)"))
    return out


def safety_findings(rc: dict, mint_acct: Optional[dict] = None,
                    limits: Optional["safety.Limits"] = None) -> List[Finding]:
    """Mint authority, freeze authority, transfer fee, risky Token-2022 extensions and LP locked %.

    Same logic as solana-token-safety-check; levels are mapped to this toolkit's names (risk -> bad).
    """
    lim = limits or safety.Limits()
    rc = rc or {}
    acct = mint_acct or {}
    out = [safety.check_mint_authority(rc, acct), safety.check_freeze_authority(rc, acct),
           safety.check_transfer_fee(rc, acct, lim), safety.check_extensions(acct, rc), safety.check_lp_locked(rc, lim)]
    return [Finding(f.name, _LEVEL[f.level], f.detail, f.value) for f in out]


def evaluate(mint: str, dex: dict, rc: dict, thresholds: Optional[Thresholds] = None,
             unique_traders_24h: Optional[int] = None, mint_acct: Optional[dict] = None,
             safety_checks: bool = True) -> Report:
    """Score a token from already-fetched API responses. Pure function.

    With safety_checks=True (default) the report also covers mint/freeze authority, transfer fee,
    Token-2022 extensions and LP locked %. `mint_acct` is an optional parsed mint account from Solana RPC.
    """
    t = thresholds or Thresholds()
    rep = Report(mint)
    if safety_checks:
        rep.findings.extend(safety_findings(rc, mint_acct))
    rep.findings.append(check_linked_wallets(rc, t))
    rep.findings.append(check_creator(rc, t))
    rep.findings.extend(check_top_holders(rc, t))
    rep.findings.extend(check_wash_trading(best_pair(dex, mint), t, unique_traders_24h))
    return rep
