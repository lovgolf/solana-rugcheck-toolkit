"""Read-only scam-sign scorer for Solana tokens."""
from .checks import Thresholds, Finding, Report, evaluate
from .sources import fetch_dexscreener, fetch_rugcheck

__all__ = ["Thresholds", "Finding", "Report", "evaluate", "fetch_dexscreener", "fetch_rugcheck"]
__version__ = "0.1.0"
