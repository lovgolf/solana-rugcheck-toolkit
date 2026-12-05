"""Token safety checks (shared with github.com/lovgolf/solana-token-safety-check). Pure functions.

Pure safety checks for a Solana token. No network access here, so it is easy to test.

Inputs are already-fetched JSON: a RugCheck report (`rc`) and/or a parsed mint account from Solana RPC (`mint_acct`).
Each check returns a Finding with a level:
  ok   - nothing worrying seen
  warn - worth a closer look
  risk - a classic scam or loss sign
  n/a  - data not available (this is NOT the same as safe)
"""
from dataclasses import asdict, dataclass, field
from typing import List, Optional

NULL_KEY = "11111111111111111111111111111111"  # the "no authority / no LP mint" placeholder


@dataclass
class Limits:
    lp_locked_ok_pct: float = 90.0     # at or above: ok
    lp_locked_warn_pct: float = 50.0   # below this: risk
    transfer_fee_risk_pct: float = 5.0
    top1_warn_pct: float = 5.0
    top1_risk_pct: float = 10.0
    top10_warn_pct: float = 30.0
    top10_risk_pct: float = 40.0


@dataclass
class Finding:
    name: str
    level: str
    detail: str
    value: Optional[float] = None


@dataclass
class Report:
    mint: str
    name: str = ""
    symbol: str = ""
    sources: List[str] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)

    def count(self, level: str) -> int:
        return sum(f.level == level for f in self.findings)

    @property
    def summary(self) -> str:
        return (f"{self.count('risk')} risk, {self.count('warn')} warn, "
                f"{self.count('ok')} ok, {self.count('n/a')} not checked")

    def to_dict(self) -> dict:
        return {"mint": self.mint, "name": self.name, "symbol": self.symbol, "sources": self.sources,
                "summary": self.summary, "findings": [asdict(f) for f in self.findings]}


def _f(x, default=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def _ok(d) -> bool:
    return bool(d) and isinstance(d, dict) and "_error" not in d


def _authority(value):
    """RugCheck sometimes returns an account object instead of a key; treat any non-empty value as 'set'."""
    if value in (None, "", NULL_KEY):
        return None
    if isinstance(value, dict):
        return "set (account object)"
    return str(value)


def _extensions(mint_acct: dict) -> dict:
    exts = ((mint_acct or {}).get("info") or {}).get("extensions") or []
    return {e.get("extension"): (e.get("state") or {}) for e in exts if isinstance(e, dict)}


# ---- authorities -----------------------------------------------------------------------------------------------

def _get_authorities(rc: dict, mint_acct: dict):
    if _ok(rc) and isinstance(rc.get("token"), dict) and rc["token"].get("isInitialized") is not None:
        t = rc["token"]
        return _authority(t.get("mintAuthority")), _authority(t.get("freezeAuthority")), "RugCheck"
    if _ok(mint_acct):
        i = mint_acct.get("info") or {}
        return _authority(i.get("mintAuthority")), _authority(i.get("freezeAuthority")), "Solana RPC"
    return "?", "?", None


def check_mint_authority(rc: dict, mint_acct: dict) -> Finding:
    mint_auth, _, src = _get_authorities(rc, mint_acct)
    if src is None:
        return Finding("mint_authority", "n/a", "mint account data unavailable")
    if mint_auth is None:
        return Finding("mint_authority", "ok", "renounced: nobody can create new tokens")
    return Finding("mint_authority", "warn", f"still set ({mint_auth}): new tokens can be created at any time")


def check_freeze_authority(rc: dict, mint_acct: dict) -> Finding:
    _, freeze, src = _get_authorities(rc, mint_acct)
    if src is None:
        return Finding("freeze_authority", "n/a", "mint account data unavailable")
    if freeze is None:
        return Finding("freeze_authority", "ok", "renounced: nobody can freeze holders' tokens")
    return Finding("freeze_authority", "risk",
                   f"still set ({freeze}): holders' tokens can be frozen so they cannot sell "
                   "(normal for regulated stablecoins, a classic honeypot sign for memecoins)")


# ---- transfer fee and Token-2022 extensions ---------------------------------------------------------------------

def check_transfer_fee(rc: dict, mint_acct: dict, lim: Limits) -> Finding:
    exts = _extensions(mint_acct)
    if "transferFeeConfig" in exts:
        st = exts["transferFeeConfig"]
        bps = _f((st.get("newerTransferFee") or {}).get("transferFeeBasisPoints"))
        pct = bps / 100
        changeable = _authority(st.get("transferFeeConfigAuthority")) is not None
        src = "Solana RPC"
    elif _ok(rc) and isinstance(rc.get("transferFee"), dict):
        pct = _f(rc["transferFee"].get("pct"))
        changeable = _authority(rc["transferFee"].get("authority")) is not None
        src = "RugCheck"
    elif _ok(mint_acct):
        return Finding("transfer_fee", "ok", "no transfer-fee extension on this mint", 0.0)
    else:
        return Finding("transfer_fee", "n/a", "transfer fee data unavailable")
    if pct >= lim.transfer_fee_risk_pct:
        lvl = "risk"
    elif pct > 0 or changeable:
        lvl = "warn"
    else:
        lvl = "ok"
    note = " and an authority can still change it" if changeable else ""
    return Finding("transfer_fee", lvl, f"{pct:g}% fee on every transfer{note} (from {src})", round(pct, 4))


RISKY_EXTENSIONS = {
    "permanentDelegate": ("risk", "a permanent delegate can move or burn tokens from ANY holder's account"),
    "nonTransferable": ("risk", "tokens cannot be transferred at all"),
    "transferHook": ("warn", "a transfer hook program runs on every transfer and could block sells"),
    "pausableConfig": ("warn", "an authority can pause all transfers"),
}


CLASSIC_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"


def check_extensions(mint_acct: dict, rc: Optional[dict] = None) -> Finding:
    if not _ok(mint_acct):
        if _ok(rc) and rc.get("tokenProgram") == CLASSIC_PROGRAM:
            return Finding("token_extensions", "ok", "classic SPL token: no Token-2022 extensions")
        return Finding("token_extensions", "n/a", "mint account not read from RPC")
    if mint_acct.get("program") != "spl-token-2022":
        return Finding("token_extensions", "ok", "classic SPL token: no Token-2022 extensions")
    exts = _extensions(mint_acct)
    hits = []
    for name, (lvl, why) in RISKY_EXTENSIONS.items():
        if name not in exts:
            continue
        st = exts[name]
        if name == "transferHook" and not st.get("programId"):
            continue  # hook slot exists but no program is set
        if name == "permanentDelegate" and _authority(st.get("delegate")) is None:
            continue
        hits.append((lvl, f"{name}: {why}"))
    das = exts.get("defaultAccountState") or {}
    if str(das.get("accountState", "")).lower() == "frozen":
        hits.append(("risk", "defaultAccountState=frozen: new holder accounts start frozen"))
    if not hits:
        return Finding("token_extensions", "ok", f"Token-2022 with {len(exts)} extension(s), none on the risky list")
    lvl = "risk" if any(l == "risk" for l, _ in hits) else "warn"
    return Finding("token_extensions", lvl, "; ".join(d for _, d in hits))


# ---- LP lock ----------------------------------------------------------------------------------------------------

def _market_usd(m: dict) -> float:
    lp = m.get("lp") or {}
    return _f(lp.get("baseUSD")) + _f(lp.get("quoteUSD"))


def check_lp_locked(rc: dict, lim: Limits) -> Finding:
    if not _ok(rc):
        return Finding("lp_locked", "n/a", "RugCheck report unavailable")
    markets = rc.get("markets") or []
    if not markets:
        return Finding("lp_locked", "n/a", "RugCheck lists no pools for this token")
    with_lp = [m for m in markets if m.get("mintLP") not in (None, "", NULL_KEY)]
    total_usd = sum(_market_usd(m) for m in markets)
    lp_usd = sum(_market_usd(m) for m in with_lp)
    if lp_usd <= 0:
        return Finding("lp_locked", "n/a",
                       f"all {len(markets)} pools are concentrated-liquidity pools without LP tokens, "
                       "so an LP lock % does not apply")
    locked_usd = sum(_market_usd(m) * min(_f((m.get("lp") or {}).get("lpLockedPct")), 100) / 100 for m in with_lp)
    pct = 100 * locked_usd / lp_usd
    lvl = "ok" if pct >= lim.lp_locked_ok_pct else ("warn" if pct >= lim.lp_locked_warn_pct else "risk")
    share = 100 * lp_usd / total_usd if total_usd else 100
    return Finding("lp_locked", lvl,
                   f"{pct:.1f}% of LP-token liquidity is locked or burned (${locked_usd:,.0f} of ${lp_usd:,.0f}; "
                   f"those pools are {share:.0f}% of the ${total_usd:,.0f} RugCheck sees)", round(pct, 2))


# ---- holders ----------------------------------------------------------------------------------------------------

def non_pool_holders(rc: dict) -> list:
    """RugCheck top holders minus liquidity pools and known exchange/program accounts."""
    exclude = set((rc.get("knownAccounts") or {}).keys())
    for m in rc.get("markets") or []:
        exclude.add(m.get("pubkey"))
        for side in ("liquidityAAccount", "liquidityBAccount"):
            exclude.add((m.get(side) or {}).get("owner"))
        for side in ("liquidityA", "liquidityB"):
            exclude.add(m.get(side))
    exclude.discard(None)
    return [h for h in (rc.get("topHolders") or [])
            if h.get("owner") not in exclude and h.get("address") not in exclude]


def check_top_holders(rc: dict, lim: Limits) -> List[Finding]:
    if not _ok(rc) or not rc.get("topHolders"):
        return [Finding("top_holder", "n/a", "holder data unavailable"),
                Finding("top10_holders", "n/a", "holder data unavailable")]
    pcts = sorted((_f(h.get("pct")) for h in non_pool_holders(rc)), reverse=True)
    top1 = pcts[0] if pcts else 0.0
    top10 = sum(pcts[:10])
    l1 = "risk" if top1 > lim.top1_risk_pct else ("warn" if top1 > lim.top1_warn_pct else "ok")
    l10 = "risk" if top10 > lim.top10_risk_pct else ("warn" if top10 > lim.top10_warn_pct else "ok")
    note = " (pools and known exchange/program accounts excluded; RugCheck cannot label every exchange wallet)"
    return [Finding("top_holder", l1, f"largest holder owns {top1:.1f}%" + note, round(top1, 2)),
            Finding("top10_holders", l10, f"top 10 holders own {top10:.1f}%" + note, round(top10, 2))]


# ---- all together -----------------------------------------------------------------------------------------------

def evaluate(mint: str, rc: Optional[dict], mint_acct: Optional[dict] = None, limits: Optional[Limits] = None) -> Report:
    lim = limits or Limits()
    rc = rc or {}
    mint_acct = mint_acct or {}
    meta = (rc.get("tokenMeta") or {}) if _ok(rc) else {}
    if not meta and _ok(mint_acct):
        meta = _extensions(mint_acct).get("tokenMetadata") or {}
    rep = Report(mint, name=meta.get("name") or "", symbol=meta.get("symbol") or "")
    rep.sources = [s for s, d in (("RugCheck", rc), ("Solana RPC", mint_acct)) if _ok(d)]
    rep.findings.append(check_mint_authority(rc, mint_acct))
    rep.findings.append(check_freeze_authority(rc, mint_acct))
    rep.findings.append(check_transfer_fee(rc, mint_acct, lim))
    rep.findings.append(check_extensions(mint_acct, rc))
    rep.findings.append(check_lp_locked(rc, lim))
    rep.findings.extend(check_top_holders(rc, lim))
    return rep
