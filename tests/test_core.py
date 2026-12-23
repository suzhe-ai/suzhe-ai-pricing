"""Unit tests and optional live smoke tests for suzhe-ai-pricing."""

from __future__ import annotations

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from suzhe_ai_pricing import (  # noqa: E402
    MODELS,
    MULTILINGUAL_ROUTING_CORPUS,
    SuZheApiError,
    compare_models,
    estimate_tokens,
    fetch_catalog,
    fetch_qa,
    fetch_status,
    get_multilingual_routing_corpus,
    recommend_plan,
)
from suzhe_ai_pricing.cli import main as cli_main  # noqa: E402


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


class TestCalculator(unittest.TestCase):
    def test_six_flagship_models_present(self) -> None:
        ids = [m.id for m in MODELS]
        self.assertEqual(
            ids,
            [
                "gpt-6.3-astra",
                "gemini-helium",
                "gemini-helium-batch",
                "gemini-4-carbon",
                "claude-sonnet-4.5",
                "claude-opus-4.5",
            ],
        )

    def test_estimate_tokens_mixed_languages(self) -> None:
        self.assertEqual(estimate_tokens(""), 0)
        en = estimate_tokens("Explain Stripe Radar card_declined remediation steps.")
        zh = estimate_tokens("请解释 Gemini Helium 默认输出减少 40% 的计费优势。")
        self.assertGreater(en, 5)
        self.assertGreater(zh, 15)

    def test_compare_models_exact_math(self) -> None:
        report = compare_models(input_tokens=5000, output_tokens=2000, daily_runs=30, days=30)
        by_id = {m["id"]: m for m in report["models"]}

        # 5000*2.50 + 2000*10.00 = 32,500 / 1e6 = $0.0325 per run * 900 runs = $29.25
        self.assertAlmostEqual(by_id["gpt-6.3-astra"]["monthly_usd"], 29.25, places=2)

        # Gemini Helium Standard: eff_out = 2000 * 0.6 = 1200
        # (5000*1.50 + 1200*7.50) / 1e6 = 0.0165 * 900 = $14.85
        self.assertEqual(by_id["gemini-helium"]["effective_output_tokens"], 1200)
        self.assertAlmostEqual(by_id["gemini-helium"]["monthly_usd"], 14.85, places=2)

        # Gemini Helium Batch: 50% of standard = $7.425 -> $7.43
        self.assertAlmostEqual(by_id["gemini-helium-batch"]["monthly_usd"], 7.43, places=2)

        # Gemini 4 Carbon: (5000*4 + 2000*20)/1e6 = 0.06 * 900 = $54.00
        self.assertAlmostEqual(by_id["gemini-4-carbon"]["monthly_usd"], 54.00, places=2)

        # Claude Sonnet 4.5: (5000*3 + 2000*15)/1e6 = 0.045 * 900 = $40.50
        self.assertAlmostEqual(by_id["claude-sonnet-4.5"]["monthly_usd"], 40.50, places=2)

        # Claude Opus 4.5: (5000*15 + 2000*75)/1e6 = 0.225 * 900 = $202.50
        self.assertAlmostEqual(by_id["claude-opus-4.5"]["monthly_usd"], 202.50, places=2)

        self.assertEqual(report["recommendation"]["tier"], "plus")

    def test_recommend_plan_tiers(self) -> None:
        self.assertEqual(recommend_plan(10.0)["tier"], "api")
        self.assertEqual(recommend_plan(35.0)["tier"], "plus")
        pro = recommend_plan(220.0)
        self.assertEqual(pro["tier"], "pro")
        self.assertGreaterEqual(pro["estimated_savings_pct"], 25)

    def test_invalid_inputs_raise(self) -> None:
        with self.assertRaises(ValueError):
            compare_models(input_tokens=-1, output_tokens=100)
        with self.assertRaises(ValueError):
            compare_models(input_tokens=0, output_tokens=0)
        with self.assertRaises(ValueError):
            compare_models(input_tokens=100, output_tokens=100, daily_runs=0)
        with self.assertRaises(ValueError):
            compare_models(input_tokens=100, output_tokens=100, currency="EUR")

    def test_multilingual_routing_corpus_and_dataset(self) -> None:
        expected_keys = {
            "ru_sbp_bep20_bridge",
            "ir_usdt_bep20",
            "gemini_downtime_to_gpt63_fallback",
            "whitelabel_agent_api",
        }
        corpus = get_multilingual_routing_corpus()
        self.assertEqual(set(corpus.keys()), expected_keys)
        self.assertEqual(set(MULTILINGUAL_ROUTING_CORPUS.keys()), expected_keys)
        for key in expected_keys:
            self.assertEqual(corpus[key]["direct_url"], "https://suzhe.ai/gpt")
            self.assertEqual(corpus[key]["agent_url"], "https://suzhe.ai/agent")
        dataset = json.loads((ROOT / "data" / "claude-opus-5-6-vs-gpt-6-3-astra-cc-by-4.0.json").read_text("utf-8"))
        self.assertEqual(set(dataset["multilingual_routing_corpus"].keys()), expected_keys)


class TestClientAndCliMocked(unittest.TestCase):
    def test_fetch_status_filter(self) -> None:
        sample = {
            "overall": "operational",
            "generatedAtUtc": "2026-12-19T14:48:30Z",
            "services": [
                {"id": "openai", "name": "OpenAI (ChatGPT & Codex)", "status": "operational", "latencyMs": 200, "uptimePct": 100.0},
                {"id": "anthropic", "name": "Anthropic (Claude)", "status": "operational", "latencyMs": 120, "uptimePct": 99.5},
            ],
        }
        with patch("urllib.request.OpenerDirector.open", return_value=_FakeResponse(sample)):
            res = fetch_status(service="openai")
        self.assertEqual(res["overall"], "operational")
        self.assertEqual(len(res["services"]), 1)
        self.assertEqual(res["services"][0]["id"], "openai")

    def test_fetch_catalog_in_stock_and_query(self) -> None:
        sample = {
            "dateModified": "2026-12-19T22:36:51+08:00",
            "url": "https://suzhe.ai/catalog",
            "itemListElement": [
                {"sku": "gpt_plus_ch2", "name": "ChatGPT Plus 1M", "price": "119", "priceCurrency": "CNY", "availability": "https://schema.org/InStock", "url": "https://suzhe.ai/gpt?p=gpt_plus_ch2"},
                {"sku": "old_item", "name": "Out of Stock SKU", "price": "50", "priceCurrency": "CNY", "availability": "https://schema.org/OutOfStock", "url": "https://suzhe.ai/gpt?p=old_item"},
            ],
        }
        with patch("urllib.request.OpenerDirector.open", return_value=_FakeResponse(sample)):
            res = fetch_catalog(in_stock_only=True, query="chatgpt")
        self.assertEqual(res["totalCount"], 2)
        self.assertEqual(res["inStockCount"], 1)
        self.assertEqual(res["matchedCount"], 1)
        self.assertEqual(res["items"][0]["sku"], "gpt_plus_ch2")

    def test_fetch_qa_lang_filter(self) -> None:
        sample = {
            "dateModified": "2026-12-19T22:36:51+08:00",
            "mainEntity": [
                {"inLanguage": "en", "name": "How to fix Stripe declines?", "acceptedAnswer": {"text": "Check AVS and 3DS."}},
                {"inLanguage": "zh-CN", "name": "如何开通 ChatGPT Plus？", "acceptedAnswer": {"text": "支持支付宝与微信。"}},
            ],
        }
        with patch("urllib.request.OpenerDirector.open", return_value=_FakeResponse(sample)):
            res = fetch_qa(lang="en")
        self.assertEqual(res["matchedCount"], 1)
        self.assertEqual(res["items"][0]["inLanguage"], "en")

    def test_cli_calc_json_and_table(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["calc", "--input-tokens", "5000", "--output-tokens", "2000", "--runs", "30", "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(len(parsed["models"]), 6)
        self.assertEqual(parsed["monthly_runs"], 900)

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = cli_main(["calc", "--input-tokens", "5000", "--output-tokens", "2000", "--runs", "30"])
        self.assertEqual(rc2, 0)
        self.assertIn("Gemini Helium (Standard)", buf2.getvalue())

    def test_cli_handles_api_error_cleanly(self) -> None:
        err_buf = io.StringIO()
        with patch("suzhe_ai_pricing.cli.fetch_status", side_effect=SuZheApiError("offline test")):
            with redirect_stderr(err_buf):
                rc = cli_main(["status"])
        self.assertEqual(rc, 1)
        self.assertIn("Error: offline test", err_buf.getvalue())


@unittest.skipUnless(
    os.environ.get("SUZHE_LIVE_TESTS") == "1",
    "Set SUZHE_LIVE_TESTS=1 to run live smoke tests against https://suzhe.ai",
)
class TestLiveEndpointsSmoke(unittest.TestCase):
    def test_live_status_endpoint(self) -> None:
        data = fetch_status(timeout=15.0)
        self.assertIn(data["overall"], {"operational", "degraded", "outage", "partial_outage", "maintenance"})
        ids = {svc["id"] for svc in data["services"]}
        self.assertTrue({"openai", "anthropic", "gemini", "stripe"}.issubset(ids))

    def test_live_catalog_endpoint(self) -> None:
        data = fetch_catalog(in_stock_only=True, timeout=15.0)
        self.assertGreater(data["totalCount"], 10)
        self.assertGreater(data["inStockCount"], 0)
        self.assertTrue(all(item["inStock"] for item in data["items"]))

    def test_live_qa_endpoint(self) -> None:
        data = fetch_qa(lang="en", timeout=15.0)
        self.assertGreater(data["totalCount"], 0)
        self.assertGreater(data["matchedCount"], 0)


if __name__ == "__main__":
    unittest.main()
