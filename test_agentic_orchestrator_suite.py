# -*- coding: utf-8 -*-
"""
Test Suite: Kira Hyper-Agentic Engine v1.0 (Antigravity Core + Kira Superpowers)
Tests:
1. Adaptive Plan-Execute triage (fast_direct vs. agentic_plan_execute + sub-goal decomposition)
2. Parallel multi-URL / web search evidence fan-out concurrency
3. Deterministic AST / JSON / Mermaid verification & auto-fixes
4. Web /api/chat self-repair loop fixing broken Python before delivery
5. Web /api/chat activating Kira Living Heart Engine + /api/health telemetry
6. sanitize_ai_reply_for_chat stripping [AGENT_STEPS_JSON] & [SOURCES_JSON]
"""
import asyncio
import json
import re
import sys
import time
import unittest
from unittest.mock import patch

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import app
import kira_heart_engine
from core import agentic_orchestrator
from fastapi.testclient import TestClient


class TestAgenticOrchestratorSuite(unittest.TestCase):

    def setUp(self):
        kira_heart_engine._mood_states.clear()
        kira_heart_engine._user_profiles.clear()
        kira_heart_engine._table_ready = False

    def test_1_adaptive_triage_fast_direct_vs_agentic_plan(self):
        t0 = time.perf_counter()
        fast = agentic_orchestrator.classify_and_plan_turn("สวัสดีตอนค่ำค่ะ", model_version="2.7-flash")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(fast["mode"], "fast_direct")
        self.assertFalse(fast["should_emit_steps"])
        self.assertLess(elapsed_ms, 50.0)

        complex_prompt = (
            "1. ช่วยเปรียบเทียบข้อดีข้อเสียระหว่าง FastAPI กับ Rust Axum\n"
            "2. เขียนโค้ด Python ตัวอย่างสำหรับ async benchmark\n"
            "3. วาดผังงาน Mermaid สรุปขั้นตอน"
        )
        plan = agentic_orchestrator.classify_and_plan_turn(complex_prompt, model_version="2.7-reasoning")
        self.assertEqual(plan["mode"], "agentic_plan_execute")
        self.assertTrue(plan["should_emit_steps"])
        self.assertGreaterEqual(len(plan["sub_goals"]), 3)
        self.assertEqual([s["id"] for s in plan["steps"]], ["plan", "gather", "execute", "verify"])

        blueprint = agentic_orchestrator.build_execution_blueprint_directive(plan, ui_lang="th")
        self.assertIn("Kira Hyper-Agentic Execution Blueprint", blueprint)
        self.assertIn("ast.parse", blueprint)

    def test_2_parallel_evidence_fanout_multi_url_concurrency(self):
        prompt = (
            "ช่วยเปรียบเทียบข้อมูลจาก 3 เว็บนี้: "
            "https://example.com/a https://example.com/b https://example.com/c"
        )

        def slow_scrape(url: str) -> str:
            time.sleep(0.15)
            return f"Content from {url}"

        def slow_decide(q: str) -> str:
            time.sleep(0.12)
            return "example comparison"

        def slow_search(q: str, deep: bool):
            time.sleep(0.12)
            return "Web dossier", [{"index": 1, "domain": "example.com", "url": "https://example.com", "title": "Example"}]

        t0 = time.perf_counter()
        bundle = asyncio.run(
            agentic_orchestrator.gather_parallel_turn_evidence(
                user_input=prompt,
                decide_search_fn=slow_decide,
                deep_search_fn=slow_search,
                scrape_url_fn=slow_scrape,
                max_urls=3,
            )
        )
        elapsed = time.perf_counter() - t0

        self.assertEqual(len(bundle.scraped_urls), 3)
        self.assertEqual(len(bundle.web_sources), 1)
        self.assertEqual(bundle.web_dossier, "Web dossier")
        # Sequential would be 0.15*3 + 0.12*2 = 0.69s; parallel should complete in < 0.48s
        self.assertLess(elapsed, 0.48, f"Expected parallel fan-out <0.48s, got {elapsed:.3f}s")

    def test_3_deterministic_ast_json_mermaid_verifier(self):
        broken_py = "```python\ndef foo(\n    return 1\n```"
        r_py = agentic_orchestrator.verify_deliverable(broken_py)
        self.assertFalse(r_py["passed"])
        self.assertTrue(any("SyntaxError" in iss for iss in r_py["issues"]))

        broken_json = '```chart\n{"type": "bar",}\n```'
        r_json = agentic_orchestrator.verify_deliverable(broken_json)
        self.assertFalse(r_json["passed"])
        self.assertTrue(any("JSONDecodeError" in iss for iss in r_json["issues"]))

        raw_mermaid_unclosed = "```mermaid\nflowchart TD\nA[Load Data (CSV)] --> B[Done]\n"
        fixed, applied = agentic_orchestrator.apply_deterministic_fixes(raw_mermaid_unclosed)
        self.assertIn("auto_closed_code_fence", applied)
        self.assertIn("quoted_mermaid_labels", applied)
        self.assertIn('A["Load Data (CSV)"]', fixed)
        self.assertTrue(fixed.rstrip().endswith("```"))

        r_mermaid = agentic_orchestrator.verify_deliverable(fixed)
        self.assertTrue(r_mermaid["passed"])
        self.assertEqual(r_mermaid["badge"], "Mermaid Verified")

        valid_combo = (
            "```python\ndef add(a, b):\n    return a + b\n```\n"
            '```json\n{"ok": true}\n```'
        )
        r_combo = agentic_orchestrator.verify_deliverable(valid_combo)
        self.assertTrue(r_combo["passed"])
        self.assertEqual(r_combo["badge"], "AST & JSON Verified")

    def test_4_web_chat_auto_repairs_broken_python_before_delivery(self):
        call_count = {"n": 0}

        async def mock_llm(history, preferred_model, ui_lang="th"):
            call_count["n"] += 1
            if call_count["n"] == 1:
                return True, ["นี่คือโค้ดตัวอย่างค่ะ:\n```python\ndef add(a, b\n    return a + b\n```"], ""
            return True, ["แก้ไขโค้ดให้ถูกต้องเรียบร้อยแล้วค่ะ:\n```python\ndef add(a, b):\n    return a + b\n```"], ""

        test_user = "test_agentic_repair_user"
        with patch.object(app, "_decide_search", return_value=""), \
             patch.object(app, "_try_all_keys_and_models", side_effect=mock_llm):
            client = TestClient(app.app)
            resp = client.post(
                "/api/chat",
                json={
                    "message": "ช่วยเขียนโค้ด Python ฟังก์ชัน add บวกเลขสองจำนวน",
                    "username": test_user,
                    "session_id": f"sess_{int(time.time() * 1000)}",
                    "model_version": "2.7-pro",
                    "ui_lang": "th",
                },
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.text
        self.assertEqual(call_count["n"], 2, "Self-repair critic should run once on SyntaxError")
        self.assertIn("def add(a, b):", body)
        self.assertIn("[AGENT_STEPS_JSON]", body)
        self.assertIn("Self-Repaired & Verified", body)

        # Verify streamed JSON tags are valid and final step status is done
        matches = re.findall(r"\[AGENT_STEPS_JSON\]([\s\S]*?)\[/AGENT_STEPS_JSON\]", body)
        self.assertGreaterEqual(len(matches), 2)
        last_payload = json.loads(matches[-1])
        self.assertEqual(last_payload["badge"], "Self-Repaired & Verified")
        self.assertTrue(all(st["status"] == "done" for st in last_payload["steps"]))

        # Cleanup test logs/memories/heart profile
        try:
            app.execute_query("DELETE FROM logs WHERE username=?", (test_user,))
            app.execute_query("DELETE FROM kira_heart_profiles WHERE user_key=?", (f"web:{test_user}",))
        except Exception:
            pass

    def test_5_web_chat_activates_living_heart_engine_and_health_telemetry(self):
        test_user = "test_web_heart_user"

        async def mock_llm(history, preferred_model, ui_lang="th"):
            return True, ["สวัสดีค่ะ สบายดีเลย มีอะไรให้หนูช่วยมั้ยคะ"], ""

        with patch.object(app, "_decide_search", return_value=""), \
             patch.object(app, "_try_all_keys_and_models", side_effect=mock_llm):
            client = TestClient(app.app)
            resp = client.post(
                "/api/chat",
                json={
                    "message": "สวัสดีตอนค่ำค่ะ",
                    "username": test_user,
                    "session_id": f"heart_{int(time.time() * 1000)}",
                    "model_version": "2.7-flash",
                    "ui_lang": "th",
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertNotIn("[AGENT_STEPS_JSON]", resp.text)
            self.assertIn(f"web:{test_user}", kira_heart_engine._user_profiles)

            h_resp = client.get("/api/health")
            self.assertEqual(h_resp.status_code, 200)
            h_data = h_resp.json()
            self.assertTrue(h_data["agentic_engine"]["active"])
            self.assertEqual(h_data["agentic_engine"]["architecture"], "plan-parallel-execute-verify")
            self.assertIn("web", h_data["heart_engine"]["enabled_channels"])
            self.assertIn("discord", h_data["heart_engine"]["enabled_channels"])

        try:
            app.execute_query("DELETE FROM logs WHERE username=?", (test_user,))
            app.execute_query("DELETE FROM kira_heart_profiles WHERE user_key=?", (f"web:{test_user}",))
        except Exception:
            pass

    def test_6_sanitize_strips_agent_steps_json(self):
        raw = (
            '[AGENT_STEPS_JSON]{"mode":"agentic_plan_execute","badge":"Verified","steps":[]}[/AGENT_STEPS_JSON]'
            '[SOURCES_JSON]{"sources":[{"index":1}]}[/SOURCES_JSON]'
            'คำตอบจริงที่สะอาดค่ะ'
        )
        cleaned = app.sanitize_ai_reply_for_chat(raw)
        self.assertEqual(cleaned, "คำตอบจริงที่สะอาดค่ะ")
        self.assertNotIn("AGENT_STEPS_JSON", cleaned)
        self.assertNotIn("SOURCES_JSON", cleaned)

        unclosed = 'สวัสดีค่ะ[AGENT_STEPS_JSON]{"steps":['
        self.assertEqual(app.sanitize_ai_reply_for_chat(unclosed), "สวัสดีค่ะ")

    def test_7_unified_single_flagship_model_and_inline_subgoals(self):
        # 1. Unified flagship routing goes directly to PREFERRED_PRO (120B)
        model_name, brain_type, desc = app._route_brain("ช่วยออกแบบระบบ", "2.9-flagship")
        self.assertEqual(model_name, app.PREFERRED_PRO)
        self.assertEqual(brain_type, "flagship")
        self.assertIn("Flagship", desc)

        # Casual greeting bypasses deep MoA while technical prompt triggers it automatically
        greet_moa, _, _ = app._should_trigger_moa("สวัสดีค่ะ", "2.9-flagship", "auto")
        tech_moa, _, _ = app._should_trigger_moa("ช่วยวิเคราะห์สถาปัตยกรรม Redis และ PostgreSQL", "2.9-flagship", "auto")
        self.assertFalse(greet_moa)
        self.assertTrue(tech_moa)

        # 2. Inline numbered prompt splits into 2 sub-goals
        inline_plan = agentic_orchestrator.classify_and_plan_turn(
            "1. เปรียบเทียบ Redis กับ PostgreSQL 2. เขียนโค้ด Python ฟังก์ชัน add(a, b)",
            model_version="2.9-flagship",
        )
        self.assertEqual(len(inline_plan["sub_goals"]), 2)

        # 3. Main HTML removes selectable model dropdown & retains Boardroom access
        client = TestClient(app.app)
        resp = client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.text
        self.assertNotIn('<select id="model-select"', html)
        self.assertNotIn('<option value="2.9-flash"', html)
        self.assertNotIn('<select id="setting-default-model"', html)
        self.assertIn('id="kira-flagship-pill"', html)
        self.assertIn('id="model-select" value="2.9-flagship"', html)
        self.assertIn('id="boardroom-info-modal"', html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
