"""DemoTrap scanner: find leftover demo/fake content in Shopify themes.

Python standard library only. Scans a theme folder or .zip, parses
templates/*.json, sections/*.json, config/settings_data.json (Shopify
JSON may contain /* */ comments) and Liquid/text files.
"""
from __future__ import annotations

import json
import re
import zipfile
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2}

# rule -> (pattern, base_severity_when_enabled, fix suggestion)
RULES: list[tuple[str, re.Pattern, str, str]] = [
    ("star-rating",
     re.compile(r"(?<![\d.])(?:[0-4]\.\d|5\.0)\s*(?:/\s*5|stars?\b|★|⭐)", re.I),
     "high", "Remove the hard-coded rating or wire it to real review data."),
    ("review-count",
     re.compile(r"\(?\b\d{1,3}(?:,\d{3})*\s+reviews?\b\)?", re.I),
     "high", "Remove the invented review count or use your real review app data."),
    ("placeholder-brand",
     re.compile(r"\b(?:TechWorld(?:\s+Electronics)?|Your\s+Brand|Brand\s+Name|"
                r"Company\s+Name|Example\s+Store|Demo\s+Store|Acme(?:\s+Inc\.?)?|"
                r"John\s+Doe|Jane\s+Doe|Lorem\s+Store)\b", re.I),
     "high", "Replace placeholder brand/name with your real store details or delete the block."),
    ("bundle-discount",
     re.compile(r"\b(?:bundle\s+deals?|quantity\s+discounts?|buy\s+\d+\s*,?\s*get\s+\d+|"
                r"\d+%\s+off\s+when\s+you\s+buy)\b", re.I),
     "high", "Delete the demo bundle/quantity discount or configure a real discount you honour."),
    ("free-shipping-claim",
     re.compile(r"\bfree\s+shipping\b(?:\s+over\s+[$€£]?\s*\d+(?:\.\d{2})?)?", re.I),
     "high", "Verify this matches your actual shipping rates; fix the claim or the rate."),
    ("countdown-or-low-stock",
     re.compile(r"\b(?:countdown|only\s+\d+\s+left(?:\s+in\s+stock)?|selling\s+fast|"
                r"limited\s+time\s+offer|hurry[,!]?\s+ends?\s+soon|offer\s+ends\s+in)\b", re.I),
     "high", "Remove fake urgency unless it reflects real stock/a real deadline."),
    ("lorem-ipsum",
     re.compile(r"\blorem\s+ipsum\b", re.I),
     "medium", "Replace placeholder copy with real product/store copy."),
]

EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
RATING_VALUE_RE = re.compile(r"^(?:[0-4]\.\d|5\.0)$")
REVIEW_BLOCK_HINT = re.compile(r"review|testimonial|rating", re.I)
EMOJI_BLOCK_HINT = re.compile(r"emoji|benefit", re.I)


@dataclass
class Finding:
    rule: str
    file: str
    block: Optional[str]
    block_type: Optional[str]
    enabled: Optional[bool]  # None = not inside a toggleable block
    severity: str
    text: str
    path: str
    fix: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Leaf:
    file: str
    path: str
    block: Optional[str]
    block_type: Optional[str]
    enabled: Optional[bool]
    text: str


def _severity(base: str, enabled: Optional[bool]) -> str:
    if enabled is False:  # latent: one click from going live
        return "medium" if base == "high" else "low"
    return base


def _strip_json_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def _walk(node, file: str, path: str, block, block_type, enabled,
          leaves: list[Leaf]) -> None:
    if isinstance(node, dict):
        # A Shopify section/block node: {type, disabled, settings, blocks...}
        if "type" in node and isinstance(node.get("type"), str):
            block_type = node["type"]
            if enabled is not False:  # disabled parent disables children
                # Shopify blocks are enabled unless "disabled": true
                enabled = not bool(node.get("disabled", False))
        for key, value in node.items():
            child_block = block
            # keys under "sections"/"blocks" are block ids
            if key in ("sections", "blocks") and isinstance(value, dict):
                for bid, bval in value.items():
                    _walk(bval, file, f"{path}.{key}.{bid}".lstrip("."), bid,
                          block_type, enabled, leaves)
                continue
            _walk(value, file, f"{path}.{key}" if path else key,
                  child_block, block_type, enabled, leaves)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            _walk(value, file, f"{path}[{i}]", block, block_type, enabled, leaves)
    elif isinstance(node, str):
        if node.strip():
            leaves.append(Leaf(file, path, block, block_type, enabled, node.strip()))
    elif isinstance(node, (int, float)) and not isinstance(node, bool):
        # e.g. settings: {"rating": 4.8} inside a rating block
        key = path.rsplit(".", 1)[-1]
        if key.lower() in ("rating", "stars", "score") and RATING_VALUE_RE.match(str(node)):
            leaves.append(Leaf(file, path, block, block_type, enabled, f"{node} stars"))


def _relevant(name: str) -> bool:
    p = name.replace("\\", "/").lstrip("./")
    if p.startswith("__MACOSX/"):
        return False
    if p.endswith(".liquid"):
        return True
    if p.endswith(".json"):
        return (p.startswith(("templates/", "sections/", "config/"))
                or "/templates/" in p or "/sections/" in p or "/config/" in p)
    return False


def _read_sources(path: Path) -> list[tuple[str, str]]:
    """Return [(display_name, text)] for relevant files in dir or zip."""
    out: list[tuple[str, str]] = []
    if path.is_dir():
        for f in sorted(path.rglob("*")):
            if f.is_file() and _relevant(str(f.relative_to(path))):
                out.append((str(f.relative_to(path)),
                            f.read_text(encoding="utf-8", errors="replace")))
    elif path.is_file() and zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            for info in sorted(zf.infolist(), key=lambda i: i.filename):
                if not info.is_dir() and _relevant(info.filename):
                    out.append((info.filename,
                                zf.read(info).decode("utf-8", errors="replace")))
    else:
        raise ValueError(f"Not a theme folder or .zip file: {path}")
    return out


def scan(path: str | Path) -> list[Finding]:
    path = Path(path)
    leaves: list[Leaf] = []
    for name, text in _read_sources(path):
        if name.endswith(".json"):
            try:
                data = json.loads(_strip_json_comments(text))
            except json.JSONDecodeError:
                # Fall back to raw-text scan so broken/demo JSON still reports.
                for i, line in enumerate(text.splitlines(), 1):
                    if line.strip():
                        leaves.append(Leaf(name, f"line {i}", None, None, None, line.strip()))
                continue
            _walk(data, name, "", None, None, None, leaves)
        else:  # liquid / text
            for i, line in enumerate(text.splitlines(), 1):
                if line.strip():
                    leaves.append(Leaf(name, f"line {i}", None, None, None, line.strip()))

    findings: list[Finding] = []
    seen: set[tuple] = set()

    def add(rule, leaf, base, fix, text=None):
        text = (text or leaf.text)[:300]
        key = (rule, leaf.file, leaf.block, text.lower())
        if key in seen:
            return
        seen.add(key)
        findings.append(Finding(rule, leaf.file, leaf.block, leaf.block_type,
                                leaf.enabled, _severity(base, leaf.enabled),
                                text, leaf.path, fix))

    for leaf in leaves:
        for rule, pattern, base, fix in RULES:
            m = pattern.search(leaf.text)
            if m:
                add(rule, leaf, base, fix, text=leaf.text)
        # Bare rating value inside a rating/review block, e.g. "4.8"
        if (RATING_VALUE_RE.match(leaf.text)
                and leaf.block_type and REVIEW_BLOCK_HINT.search(leaf.block_type)):
            add("star-rating", leaf, "high",
                "Remove the hard-coded rating or wire it to real review data.")
        # Emoji benefit blocks: emoji-heavy copy or emoji/benefit block type
        emojis = EMOJI_RE.findall(leaf.text)
        if len(emojis) >= 2 or (emojis and leaf.block_type
                                and EMOJI_BLOCK_HINT.search(leaf.block_type)):
            add("emoji-benefits", leaf, "medium",
                "Check these benefit claims are true for this product; remove demo emoji blocks.")

    # Repeated identical review/testimonial text (demo reviews pasted 3x)
    groups: dict[str, list[Leaf]] = defaultdict(list)
    for leaf in leaves:
        norm = re.sub(r"\s+", " ", leaf.text.lower()).strip()
        if len(norm) >= 30:
            groups[norm].append(leaf)
    for norm, dupes in groups.items():
        # distinct locations (different block or path)
        spots = {(d.file, d.block, d.path) for d in dupes}
        if len(spots) >= 2:
            first = dupes[0]
            add("repeated-review-text", first, "high",
                f"Same text appears {len(spots)} times — likely demo reviews. "
                "Replace with real, distinct reviews or delete the block.")

    findings.sort(key=lambda f: (-SEVERITY_ORDER[f.severity], f.file, f.rule, f.text))
    return findings


def summarize(findings: Iterable[Finding]) -> dict:
    findings = list(findings)
    counts = Counter(f.severity for f in findings)
    return {
        "total": len(findings),
        "high": counts.get("high", 0),
        "medium": counts.get("medium", 0),
        "low": counts.get("low", 0),
        "enabled": sum(1 for f in findings if f.enabled is True),
        "disabled": sum(1 for f in findings if f.enabled is False),
    }
