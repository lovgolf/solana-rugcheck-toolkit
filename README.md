# solana-rugcheck-toolkit

A small, **read-only** Python tool that scores a Solana token for common scam signs, using two public, key-less APIs
([DexScreener](https://docs.dexscreener.com/api/reference) and [RugCheck](https://api.rugcheck.xyz/swagger/index.html)).

It only makes HTTP GET requests. There is no wallet, no signing, no API key and no trading code in this repo.

## What it checks

| Check | Why it matters |
|---|---|
| Linked wallets | RugCheck "insider networks" holding a big share of supply can sell together. |
| Creator stake | A creator still holding a lot can sell into buyers at any time. |
| Top holders | One wallet (or ten) owning much of the supply is a crash risk. Pools and known exchange accounts are excluded. |
| Volume vs liquidity | 24h volume that is dozens of times the pool size is a classic sign of wash trading. |
| Liquidity | A tiny pool means you can't exit without moving the price. |
| Volume per trader | A few wallets trading back and forth show up as high volume and many trades per unique trader. Needs unique-trader data, which you can pass in. |

Each check returns `ok`, `warn`, `bad` or `n/a` (data missing, which is **not** the same as safe).
The default limits are conservative starting points. They are not tuned, proven or optimal. Change them with `Thresholds(...)`.

## Quick start

Needs Python 3.9+ and nothing else (standard library only).

```bash
git clone https://github.com/lovgolf/solana-rugcheck-toolkit
cd solana-rugcheck-toolkit

# offline demo with made-up numbers
python examples/sample_report.py

# run the tests (offline)
python -m unittest discover -s tests -v

# check a real token (needs internet); BONK's public mint as an example
python -m rugcheck_toolkit.cli DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263
python -m rugcheck_toolkit.cli DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 --json
```

Use it from Python:

```python
from rugcheck_toolkit import evaluate, fetch_dexscreener, fetch_rugcheck, Thresholds

mint = "..."
report = evaluate(mint, fetch_dexscreener(mint), fetch_rugcheck(mint), Thresholds(max_creator_pct=3))
print(report.verdict, report.score)
```

## Limits (please read)

- These are heuristics. A token can pass every check and still go to zero, and a good token can trip one.
- Public APIs can be wrong, delayed or rate-limited. Response formats can change.
- It says nothing about future price.

## Disclaimer

For education and research only. **Not financial advice.** No profit is promised or implied. Memecoins are extremely
risky and most lose money. Use at your own risk.

## License

MIT, see [LICENSE](LICENSE).
