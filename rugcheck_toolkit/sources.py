"""Thin, read-only clients for two public, key-less APIs. Only HTTP GET is used. Nothing here can trade or sign."""
import json
import urllib.error
import urllib.request

DEXSCREENER = "https://api.dexscreener.com/latest/dex/tokens/{mint}"
RUGCHECK = "https://api.rugcheck.xyz/v1/tokens/{mint}/report"


def _get_json(url: str, timeout: float = 15.0):
    req = urllib.request.Request(url, headers={"User-Agent": "solana-rugcheck-toolkit/0.1 (read-only)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {"_error": str(exc)}


def fetch_dexscreener(mint: str) -> dict:
    """Return the DexScreener response, or {"_error": ...}."""
    return _get_json(DEXSCREENER.format(mint=mint))


def fetch_rugcheck(mint: str) -> dict:
    """Return the RugCheck report, or {"_error": ...}."""
    return _get_json(RUGCHECK.format(mint=mint))


def best_pair(dex: dict, mint: str):
    """The Solana pair for `mint` with the most liquidity, or None."""
    pairs = [p for p in (dex or {}).get("pairs") or []
             if p.get("chainId") == "solana" and (p.get("baseToken") or {}).get("address") == mint]
    if not pairs:
        return None
    return max(pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))
