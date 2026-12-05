"""Read-only scam-sign scorer for Solana tokens."""
from .checks import Thresholds, Finding, Report, evaluate, safety_findings
from .safety import Limits as SafetyLimits
from .sources import fetch_dexscreener, fetch_mint_account, fetch_rugcheck

__all__ = ["Thresholds", "Finding", "Report", "evaluate", "safety_findings", "SafetyLimits",
           "fetch_dexscreener", "fetch_mint_account", "fetch_rugcheck"]
__version__ = "0.2.0"
