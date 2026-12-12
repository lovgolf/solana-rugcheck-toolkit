![banner](assets/banner.png)

# solana-rugcheck-toolkit

[![tests](https://github.com/lovgolf/solana-rugcheck-toolkit/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/lovgolf/solana-rugcheck-toolkit/actions/workflows/tests.yml) ![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

A small, **read-only** Python tool that scores a Solana token for common scam signs, using two public, key-less APIs
([DexScreener](https://docs.dexscreener.com/api/reference) and [RugCheck](https://api.rugcheck.xyz/swagger/index.html)).

It only makes HTTP GET requests (plus a read-only `getAccountInfo` call to the public Solana RPC for Token-2022 tokens,
or when RugCheck is down). There is no wallet, no signing, no API key and no trading code in this repo.

**New in 0.2:** mint authority, freeze authority, transfer fee, risky Token-2022 extensions and LP locked % (the same
checks as [solana-token-safety-check](https://github.com/lovgolf/solana-token-safety-check)). Turn them off with
`--no-safety`, or skip the RPC call with `--no-rpc`.

## What it checks

| Check | Why it matters |
|---|---|
| Mint authority | If it is still set, more tokens can be printed at any time. |
| Freeze authority | If it is still set, holders' tokens can be frozen so they can't sell (a classic honeypot). Normal for regulated stablecoins like USDC. |
| Transfer fee | Token-2022 tokens can take a cut of every transfer, and the fee can sometimes be raised later. |
| Risky Token-2022 extensions | Permanent delegate (can move tokens out of any wallet), transfer hook, pausable, non-transferable, default-frozen accounts. |
| LP locked % | Share of LP-token liquidity that is locked or burned. Unlocked liquidity can be pulled in one transaction. |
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

Real output for BONK, run on 05 Dec 2026 10:51 IST (live numbers change all the time):

```text
Token DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263
Verdict: AVOID   (flag score 23/100)

[ ok ] mint_authority       renounced: nobody can create new tokens
[ ok ] freeze_authority     renounced: nobody can freeze holders' tokens
[ ok ] transfer_fee         0% fee on every transfer (from RugCheck)
[ ok ] token_extensions     classic SPL token: no Token-2022 extensions
[warn] lp_locked            83.6% of LP-token liquidity is locked or burned ($249,597 of $298,712; those pools are 28% of the $1,052,565 RugCheck sees)
[ ok ] linked_wallets       1 linked-wallet network(s) hold 0.1% of supply (limit 10%)
[ ok ] creator_stake        creator wallet holds 0.0% of supply (limit 5%)
[BAD ] top_holder           largest non-pool holder owns 10.4% (limit 10%)
[BAD ] top10_holders        top 10 non-pool holders own 40.8% (limit 40%)
[ ok ] volume_vs_liquidity  24h volume is 1.3x pool liquidity (limit 40x)
[ ok ] liquidity            pool liquidity $176,268 (minimum $10,000)
[ n/a] volume_per_trader    unique-trader data not provided (DexScreener does not expose it)

Not financial advice. 'No red flags' does not mean safe.
```

Even a large, well-known token trips some checks: BONK's biggest holders include exchange wallets that the API can't
always label, and most of its liquidity sits in concentrated-liquidity pools where "LP locked" does not apply (the line
says how much it could measure). The tool reports facts; it can't judge context for you.

Use it from Python:

```python
from rugcheck_toolkit import evaluate, fetch_dexscreener, fetch_mint_account, fetch_rugcheck, Thresholds

mint = "..."
report = evaluate(mint, fetch_dexscreener(mint), fetch_rugcheck(mint), Thresholds(max_creator_pct=3),
                  mint_acct=fetch_mint_account(mint))  # mint_acct is optional
print(report.verdict, report.score)
```

## Limits (please read)

- These are heuristics. A token can pass every check and still go to zero, and a good token can trip one.
- Public APIs can be wrong, delayed or rate-limited. Response formats can change.
- "LP locked %" only covers pools with LP tokens. Concentrated-liquidity pools (Orca Whirlpools, Meteora DLMM,
  Raydium CLMM) use position NFTs, so the share of liquidity actually measured is printed with the result.
- It says nothing about future price.

## Disclaimer

For education and research only. **Not financial advice.** No profit is promised or implied. Memecoins are extremely
risky and most lose money. Use at your own risk.

## More free tools

Read-only research tools from the same author. None of them trade, sign or need a wallet.

- [solana-token-safety-check](https://github.com/lovgolf/solana-token-safety-check): mint/freeze authority, transfer fee, LP locked %, top holders for any Solana token
- [liquidity-volume-check](https://github.com/lovgolf/liquidity-volume-check): 24h volume vs pool liquidity, with a wash-volume warning
- [trading-repo-safety-scanner](https://github.com/lovgolf/trading-repo-safety-scanner): scan a "free trading bot" repo for key-stealing code before you run it
- [backtest-fee-reality-check](https://github.com/lovgolf/backtest-fee-reality-check): see how fees and slippage turn a "winning" backtest into a loser
- [lookahead-bias-checker](https://github.com/lovgolf/lookahead-bias-checker): find backtests that secretly use tomorrow's price
- [awesome-solana-token-safety](https://github.com/lovgolf/awesome-solana-token-safety): free checks to run before buying a Solana token, and their limits
- [solana-copytrade-wallet-grader](https://github.com/lovgolf/solana-copytrade-wallet-grader): grade whether copying a Solana wallet would still pay when you arrive late
- [honest-crypto-backtester](https://github.com/lovgolf/honest-crypto-backtester) · [paper-trading-bot-template](https://github.com/lovgolf/paper-trading-bot-template) · [crypto-trading-research-notes](https://github.com/lovgolf/crypto-trading-research-notes)

## License

MIT, see [LICENSE](LICENSE).
