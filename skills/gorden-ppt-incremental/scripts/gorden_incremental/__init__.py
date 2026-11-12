"""Deterministic, stdlib-only core for the Gorden PPT incremental skill."""

from .security import PPTXSecurityError, preflight_pptx, sha256_file

__all__ = ["PPTXSecurityError", "preflight_pptx", "sha256_file"]
__version__ = "0.1.0"
