# suzhe-ai-pricing

Zero-dependency Python CLI & SDK (`Python >= 3.9`, standard library only) for:

- **Offline 2026 flagship token estimation & 6-model monthly bill comparison** (**GPT-6.3 Astra / GPT-Live-1.2**, **Gemini Helium Standard & Batch (`-40%` output)**, **Gemini 4 Carbon**, **Claude Sonnet 4.5**, **Claude Opus 4.5**).
- **Live 15-minute AI service health telemetry** for OpenAI, Anthropic, Cursor, Google Gemini, xAI Grok, and Stripe Billing (`https://suzhe.ai/ai-status.json`).
- **Live Schema.org catalog pricing & honest stock lookup** (`https://suzhe.ai/ai-catalog.json`).
- **Bilingual structured Q&A lookup** (`https://suzhe.ai/ai-qa.json`).

100% read-only, zero runtime dependencies, zero API keys, and full `HTTP_PROXY` / `HTTPS_PROXY` support.

## Installation

```bash
pip install suzhe-ai-pricing
```

Run directly from a checkout without installing third-party dependencies:

```bash
PYTHONPATH=src python -m suzhe_ai_pricing --help
```

## CLI Quick Start

```bash
# 1. Check live 15-minute health status & latency (ms)
suzhe-ai status
suzhe-ai status --service openai

# 2. Query live catalog SKUs (optionally in-stock only)
suzhe-ai catalog --in-stock
suzhe-ai catalog --in-stock --query chatgpt

# 3. Offline 6-flagship monthly bill comparison
suzhe-ai calc --input-tokens 5000 --output-tokens 2000 --runs 30
suzhe-ai calc --text "Refactor 12 TypeScript modules with full unit tests" --runs 60 --currency CNY

# 4. Read bilingual canonical Q&A
suzhe-ai qa
suzhe-ai qa --lang en --query stripe
```

All commands also accept `--json` for scripting and CI pipelines.

## Python SDK Usage

```python
from suzhe_ai_pricing import (
    compare_models,
    estimate_tokens,
    fetch_catalog,
    fetch_qa,
    fetch_status,
)

# Offline token & monthly cost comparison across 6 flagship models
tokens = estimate_tokens("Compare Gemini Helium Batch vs GPT-6.3 Astra.")
report = compare_models(input_tokens=5000, output_tokens=2000, daily_runs=30)
print(report["recommendation"]["summary"])
for row in report["models"]:
    print(row["name"], f"${row['monthly_usd']:.2f}/mo")

# Live read-only public JSON APIs (automatically honors HTTPS_PROXY / HTTP_PROXY)
status = fetch_status(service="openai")
catalog = fetch_catalog(in_stock_only=True, query="chatgpt")
qa = fetch_qa(lang="en")
```

## Links

- 2026 AI API Pricing Matrix: [https://suzhe.ai/en/ai-api-pricing](https://suzhe.ai/en/ai-api-pricing)
- Web Token Counter: [https://suzhe.ai/en/token-counter](https://suzhe.ai/en/token-counter)
- Interactive AI Plan Finder: [https://suzhe.ai/en/ai-plan-finder](https://suzhe.ai/en/ai-plan-finder)
- ChatGPT Pro 50X vs Gemini Ultra Comparison: [https://suzhe.ai/en/chatgpt-pro-50x-vs-gemini-ultra](https://suzhe.ai/en/chatgpt-pro-50x-vs-gemini-ultra)
- Documentation (Read the Docs): [https://suzhe-ai-docs.readthedocs.io/en/latest/](https://suzhe-ai-docs.readthedocs.io/en/latest/)
- Live AI Status Radar: [https://suzhe.ai/en/ai-status](https://suzhe.ai/en/ai-status)
- Open Pricing Dataset (CC BY 4.0): [https://suzhe-ai.github.io/ai-pricing-index/](https://suzhe-ai.github.io/ai-pricing-index/)
- Chinese Billing & Error Guide: [https://suzhe-ai.github.io/ai-subscription-billing-guide/](https://suzhe-ai.github.io/ai-subscription-billing-guide/)
- MCP Server (`@suzhe-ai/ai-pricing-mcp` v1.3.0): [https://github.com/suzhe-ai/ai-pricing-mcp](https://github.com/suzhe-ai/ai-pricing-mcp) (Remote Streamable HTTP: [https://suzhe.ai/mcp](https://suzhe.ai/mcp))

## License

MIT
