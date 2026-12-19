"""DemoTrap CLI.

Usage:
    demotrap scan <theme-folder-or-zip> [--format text|json|markdown|html]
                                         [--output FILE]
                                         [--fail-on high|medium|any|never]

Exit codes: 0 = no findings at/above --fail-on (default: high),
1 = findings at/above threshold, 2 = usage/input error.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .report import RENDERERS
from .scanner import SEVERITY_ORDER, scan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="demotrap",
                                     description="Find leftover demo/fake content in a Shopify theme.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("scan", help="Scan a theme folder or .zip")
    p.add_argument("path", help="Theme folder or .zip file")
    p.add_argument("--format", choices=sorted(RENDERERS), default="text")
    p.add_argument("-o", "--output", help="Write report to this file instead of stdout")
    p.add_argument("--fail-on", choices=["high", "medium", "any", "never"],
                   default="high", help="Severity that makes exit code 1 (default: high)")
    args = parser.parse_args(argv)

    try:
        findings = scan(args.path)
    except (ValueError, OSError) as exc:
        print(f"demotrap: {exc}", file=sys.stderr)
        return 2

    report = RENDERERS[args.format](findings, args.path)
    if args.output:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"Wrote {args.format} report to {args.output} "
              f"({len(findings)} findings)")
    else:
        sys.stdout.write(report)

    if args.fail_on == "never":
        return 0
    threshold = 0 if args.fail_on == "any" else SEVERITY_ORDER[args.fail_on]
    return 1 if any(SEVERITY_ORDER[f.severity] >= threshold for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
