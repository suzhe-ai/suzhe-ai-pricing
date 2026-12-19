"""Command-line interface for `suzhe-ai` (stdlib argparse only)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional, Sequence

from . import __version__
from .calculator import CURRENCY_RATES, compare_models, estimate_tokens, format_currency
from .client import DEFAULT_TIMEOUT, SuZheApiError, fetch_catalog, fetch_qa, fetch_status


def _safe_print(text: str = "") -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "utf-8"
        print(text.encode(enc, errors="replace").decode(enc, errors="replace"))


def _add_network_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--proxy",
        default=None,
        help="Optional HTTP/HTTPS proxy URL (overrides HTTPS_PROXY / HTTP_PROXY).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Request timeout in seconds (default: {DEFAULT_TIMEOUT:.0f}).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="suzhe-ai",
        description="Zero-dependency CLI for 2026 AI token pricing benchmarks and SuZhe AI public JSON APIs.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser(
        "status",
        help="Fetch 15-minute live health & latency for OpenAI, Anthropic, Cursor, Gemini, Grok, and Stripe.",
    )
    p_status.add_argument(
        "--service",
        default=None,
        help="Optional filter (e.g. openai, anthropic, cursor, gemini, grok, stripe).",
    )
    _add_network_args(p_status)

    p_catalog = sub.add_parser(
        "catalog",
        help="Query live Schema.org SKU pricing and stock availability from suzhe.ai/ai-catalog.json.",
    )
    p_catalog.add_argument(
        "--in-stock",
        action="store_true",
        help="Show only currently InStock SKUs.",
    )
    p_catalog.add_argument(
        "--query",
        default=None,
        help="Optional case-insensitive filter across SKU and product name.",
    )
    p_catalog.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Maximum rows to print in table view (default: 30; 0 for all).",
    )
    _add_network_args(p_catalog)

    p_calc = sub.add_parser(
        "calc",
        help="Offline token estimator & 6-flagship monthly API bill comparison.",
    )
    p_calc.add_argument(
        "--input-tokens",
        type=int,
        default=None,
        help="Input tokens per run (auto-estimated if --text is provided).",
    )
    p_calc.add_argument(
        "--output-tokens",
        type=int,
        default=None,
        help="Raw output tokens per run (defaults to input_tokens * --output-ratio).",
    )
    p_calc.add_argument(
        "--text",
        default=None,
        help="Optional prompt text to estimate --input-tokens offline.",
    )
    p_calc.add_argument(
        "--output-ratio",
        type=float,
        default=0.6,
        help="Output-to-input token ratio when --output-tokens is omitted (default: 0.6).",
    )
    p_calc.add_argument(
        "--runs",
        type=int,
        default=30,
        help="Runs per day (default: 30; multiplied by --days for monthly total).",
    )
    p_calc.add_argument(
        "--days",
        type=int,
        default=30,
        help="Billing days per month (default: 30).",
    )
    p_calc.add_argument(
        "--currency",
        default="USD",
        choices=sorted(CURRENCY_RATES.keys()),
        help="Display currency (default: USD).",
    )
    p_calc.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )

    p_qa = sub.add_parser(
        "qa",
        help="Fetch bilingual canonical Q&A entries from suzhe.ai/ai-qa.json.",
    )
    p_qa.add_argument(
        "--lang",
        default=None,
        help="Optional language filter (e.g. en, zh-CN).",
    )
    p_qa.add_argument(
        "--query",
        default=None,
        help="Optional keyword filter across questions and answers.",
    )
    _add_network_args(p_qa)

    return parser


def _cmd_status(args: argparse.Namespace) -> int:
    data = fetch_status(service=args.service, timeout=args.timeout, proxy=args.proxy)
    if args.as_json:
        _safe_print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    _safe_print(f"SuZhe AI Live Status Radar | Overall: {data['overall'].upper()} | UTC: {data['generatedAtUtc']}")
    _safe_print("-" * 86)
    _safe_print(f"{'ID':<11} {'SERVICE':<34} {'STATUS':<13} {'LATENCY':>9} {'UPTIME':>9}")
    _safe_print("-" * 86)
    services = data.get("services", [])
    if not services:
        _safe_print("No matching services found.")
    for svc in services:
        latency = f"{svc.get('latencyMs', '-')} ms"
        uptime = f"{svc.get('uptimePct', '-')}%"
        _safe_print(
            f"{str(svc.get('id', '')):<11} "
            f"{str(svc.get('name', ''))[:33]:<34} "
            f"{str(svc.get('status', '')):<13} "
            f"{latency:>9} {uptime:>9}"
        )
    _safe_print("-" * 86)
    _safe_print(f"Dashboard: {data['radarUrl']}")
    return 0


def _cmd_catalog(args: argparse.Namespace) -> int:
    data = fetch_catalog(
        query=args.query,
        in_stock_only=args.in_stock,
        timeout=args.timeout,
        proxy=args.proxy,
    )
    if args.as_json:
        _safe_print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    items = data["items"]
    shown = items if args.limit <= 0 else items[: args.limit]
    _safe_print(
        f"SuZhe AI Live Catalog | Updated: {data['dateModified']} | "
        f"Matched: {data['matchedCount']} (InStock total: {data['inStockCount']}/{data['totalCount']})"
    )
    _safe_print("-" * 92)
    _safe_print(f"{'SKU':<28} {'STOCK':<11} {'PRICE':>11}  {'NAME'}")
    _safe_print("-" * 92)
    if not shown:
        _safe_print("No matching catalog items.")
    for item in shown:
        price_str = f"{item['price']} {item['priceCurrency']}"
        _safe_print(
            f"{item['sku'][:27]:<28} "
            f"{item['availability'][:10]:<11} "
            f"{price_str:>11}  "
            f"{item['name']}"
        )
    if len(shown) < len(items):
        _safe_print(f"... showing {len(shown)} of {len(items)} items (pass --limit 0 to show all)")
    _safe_print("-" * 92)
    _safe_print(f"Catalog: {data['catalogUrl']}")
    return 0


def _cmd_calc(args: argparse.Namespace) -> int:
    if args.input_tokens is None:
        if args.text is not None:
            in_tok = estimate_tokens(args.text)
        else:
            in_tok = 5000
    else:
        in_tok = args.input_tokens

    if args.output_tokens is None:
        if args.output_ratio <= 0:
            raise ValueError("--output-ratio must be > 0")
        out_tok = max(50, round(in_tok * args.output_ratio))
    else:
        out_tok = args.output_tokens

    report = compare_models(
        input_tokens=in_tok,
        output_tokens=out_tok,
        daily_runs=args.runs,
        days=args.days,
        currency=args.currency,
    )
    if args.as_json:
        _safe_print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    _safe_print(
        f"2026 Flagship AI Cost Comparison | "
        f"{report['input_tokens']:,} in / {report['output_tokens']:,} out tokens x "
        f"{report['daily_runs']} runs/day x {report['days']} days = "
        f"{report['monthly_runs']:,} runs/mo ({report['monthly_tokens_million']:.2f}M raw tokens)"
    )
    _safe_print("-" * 102)
    _safe_print(
        f"{'MODEL':<37} {'IN/OUT ($/1M)':<15} {'EFF OUT':>8} "
        f"{'PER RUN':>10} {'MONTHLY (' + report['currency'] + ')':>16}  NOTE"
    )
    _safe_print("-" * 102)
    for row in report["models"]:
        rates = f"${row['input_per_1m_usd']:.2f}/${row['output_per_1m_usd']:.2f}"
        per_run = format_currency(row["per_run_usd"], report["currency"])
        short_note = "-40% out" if row["output_multiplier"] < 1.0 else ""
        _safe_print(
            f"{row['name'][:36]:<37} "
            f"{rates:<15} "
            f"{row['effective_output_tokens']:>8,} "
            f"{per_run:>10} "
            f"{row['monthly_formatted']:>16}  {short_note}"
        )
    _safe_print("-" * 102)
    _safe_print(f"Verdict : {report['recommendation']['summary']}")
    _safe_print(f"Web Tool: {report['web_tool']}")
    return 0


def _cmd_qa(args: argparse.Namespace) -> int:
    data = fetch_qa(
        lang=args.lang,
        query=args.query,
        timeout=args.timeout,
        proxy=args.proxy,
    )
    if args.as_json:
        _safe_print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    _safe_print(
        f"SuZhe AI Structured Q&A | Updated: {data['dateModified']} | "
        f"Matched: {data['matchedCount']}/{data['totalCount']}"
    )
    _safe_print("-" * 86)
    items = data["items"]
    if not items:
        _safe_print("No matching Q&A entries.")
    for idx, item in enumerate(items, start=1):
        _safe_print(f"[{idx}] ({item['inLanguage']}) {item['question']}")
        _safe_print(f"    {item['answer']}")
        _safe_print("")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        if args.command == "status":
            return _cmd_status(args)
        if args.command == "catalog":
            return _cmd_catalog(args)
        if args.command == "calc":
            return _cmd_calc(args)
        if args.command == "qa":
            return _cmd_qa(args)
        parser.error(f"Unknown command: {args.command}")
        return 2
    except (SuZheApiError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
