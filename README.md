# DemoTrap 🪤

**Find the fake stuff hiding in your Shopify theme — before your customers do.**

DemoTrap scans a Shopify theme folder or `.zip` *before you publish* and flags
leftover demo content: fake star ratings, invented review counts, copy-pasted
testimonials, placeholder brands, demo bundle discounts, free-shipping claims
that don't match your rates, fake countdowns/low-stock urgency, lorem ipsum,
and emoji benefit blocks. For every hit it tells you the file, the block,
whether that block is **enabled or disabled**, the exact text, and how to fix it.

Pure Python standard library. No API keys, no accounts, no network calls.

## Why this exists

A real store owner redesigning his shop found a hard-coded **4.8 rating with
“(345 Reviews)”**, three identical reviews praising a fictional electronics
store, and bundle-deal discounts sitting inside his theme templates. Most were
disabled — but one product template had the fake rating and bundle deals
**enabled and live**. He never approved any of it; it shipped with the theme.

Theme detectors tell you *which* theme a store uses. DemoTrap lints the theme
files themselves, locally, before they go live — including disabled blocks,
because “disabled” is one click away from “live”.

## Install

```bash
git clone https://github.com/codedbyhan/demotrap.git
cd demotrap
pip install .          # or just run it in place, see below
```

Requires Python 3.10+. No dependencies.

## Usage

```bash
# Scan a theme folder
demotrap scan path/to/theme

# Scan a theme zip (as downloaded from Shopify: Online Store → Themes → Download)
demotrap scan my-theme.zip

# Reports
demotrap scan my-theme.zip --format markdown -o report.md
demotrap scan my-theme.zip --format html     -o report.html
demotrap scan my-theme.zip --format json

# CI / pre-publish gate
demotrap scan my-theme.zip --fail-on high     # default: exit 1 on high findings
demotrap scan my-theme.zip --fail-on never    # report only, always exit 0
```

No install? Run from the repo root:

```bash
PYTHONPATH=src python3 -m demotrap scan examples/bad-theme
PYTHONPATH=src python3 -m demotrap scan examples/clean-theme
```

### Exit codes

| Code | Meaning |
|------|---------|
| 0 | No findings at/above `--fail-on` threshold |
| 1 | Findings at/above threshold (default: any **high**) |
| 2 | Bad input (not a folder/zip) |

### Severity

- **High** — enabled fake/demo content customers can see (fake rating, invented
  review count, placeholder brand, bundle discount, free-shipping claim, fake urgency).
- **Medium** — the same content in a **disabled** block (latent: one click from
  live), or enabled lorem ipsum / emoji benefit blocks.
- **Low** — disabled lorem ipsum / emoji blocks.

## What it scans

- `templates/*.json`, `sections/*.json`, `config/settings_data.json`
  (including Shopify's `/* */` JSON comments; block `disabled` state is tracked)
- `*.liquid` files anywhere in the theme

## What it flags

| Rule | Example |
|------|---------|
| `star-rating` | `4.8`, `4.9 stars`, `"rating": 4.8` in a rating block |
| `review-count` | `(345 Reviews)` |
| `repeated-review-text` | Same testimonial pasted 3× |
| `placeholder-brand` | `TechWorld Electronics`, `Your Brand`, `John Doe` |
| `bundle-discount` | `Bundle Deals`, `Buy 2, Get 1`, quantity discounts |
| `free-shipping-claim` | `Free shipping over $75` |
| `countdown-or-low-stock` | `Only 3 left in stock!`, `selling fast` |
| `lorem-ipsum` | `Lorem ipsum dolor…` |
| `emoji-benefits` | `🚚 Fast delivery 💎 Premium quality 🔥 Best seller` |

## Try the sample themes

`examples/bad-theme/` is a miniature theme containing every trap above
(including a disabled 4.8 / “345 Reviews” block).
`examples/clean-theme/` is an honest storefront theme — it scans clean.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
# or, if you have pytest:
PYTHONPATH=src pytest
```

## Limitations (honest ones)

- Pattern-based: it flags suspicious text for a human to judge. A real
  “free shipping over $75” you actually honour will still be flagged — that's
  the point: verify the claim matches your rates, then ignore it.
- It reads theme files, not your live store, review app, or metafields.
- Review text stored in an app/metafield won't be seen.

## Roadmap ideas

- Compare shipping/returns claims against merchant-entered policies
- More placeholder patterns + custom rule files
- GitHub Action wrapper

## License

MIT — see [LICENSE](LICENSE).
