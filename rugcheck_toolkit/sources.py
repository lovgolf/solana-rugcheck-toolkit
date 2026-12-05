"""Thin, read-only clients for two public, key-less APIs. Only HTTP GET is used. Nothing here can trade or sign."""
import json
import urllib.error
import urllib.request

DEXSCREENER = "https://api.dexscreener.com/latest/dex/tokens/{mint}"
RUGCHECK = "https://api.rugcheck.xyz/v1/tokens/{mint}/report"
SOLANA_RPC = "https://api.mainnet-beta.solana.com"


def _get_json(url: str, timeout: float = 15.0):
    req = urllib.request.Request(url, headers={"User-Agent": "solana-rugcheck-toolkit/0.1 (read-only)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        return {"_error": str(exc)}


def fetch_dexscreener(mint: str) -> dict:
    """Return the DexScreener response, or {"_error": ...}."""
    return _get_json(DEXSCREENER.format(mint=mint))


def fetch_rugcheck(mint: str) -> dict:
    """Return the RugCheck report, or {"_error": ...}."""
    return _get_json(RUGCHECK.format(mint=mint))


def fetch_mint_account(mint: str, rpc_url: str = SOLANA_RPC, timeout: float = 15.0) -> dict:
    """The mint account from a public Solana RPC node (read-only getAccountInfo), or {"_error": ...}.

    Returns {"program": "spl-token" | "spl-token-2022", "info": {...parsed mint...}}.
    """
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                       "params": [mint, {"encoding": "jsonParsed"}]}).encode()
    req = urllib.request.Request(rpc_url, data=body, headers={"User-Agent": "solana-rugcheck-toolkit/0.2 (read-only)",
                                                              "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        return {"_error": str(exc)}
    if "error" in out:
        return {"_error": str(out["error"])}
    value = (out.get("result") or {}).get("value")
    data = (value or {}).get("data") or {}
    if not isinstance(data, dict) or (data.get("parsed") or {}).get("type") != "mint":
        return {"_error": "not a token mint"}
    return {"program": data.get("program"), "info": data["parsed"].get("info") or {}}


def best_pair(dex: dict, mint: str):
    """The Solana pair for `mint` with the most liquidity, or None."""
    pairs = [p for p in (dex or {}).get("pairs") or []
             if p.get("chainId") == "solana" and (p.get("baseToken") or {}).get("address") == mint]
    if not pairs:
        return None
    return max(pairs, key=lambda p: float((p.get("liquidity") or {}).get("usd") or 0))
