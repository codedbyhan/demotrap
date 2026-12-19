"""DemoTrap — find leftover demo/fake content in Shopify themes."""

from .scanner import Finding, scan, summarize

__version__ = "0.1.0"
__all__ = ["Finding", "scan", "summarize", "__version__"]
