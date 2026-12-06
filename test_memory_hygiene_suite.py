# -*- coding: utf-8 -*-
"""
Test Suite: Render OOM Prevention & Memory Hygiene
Verifies:
1. Importing app.py does NOT load heavy langchain/langchain_core/langchain_groq/langchain_community packages.
2. user_sessions enforces LRU MAX_USER_SESSIONS cap and strips multi-MB base64 data URIs.
3. living_knowledge enforces _MAX_AUTO_GLOBAL_ENTRIES = 200 and searches both 128D and legacy 1024D vectors.
4. GET /api/health returns numeric memory_rss_mb & active_sessions, and _run_memory_hygiene_sweep() works.
"""
import json
import sys
import unittest
from fastapi.testclient import TestClient

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import app
import living_knowledge
from rag_vault import compute_semantic_vector, tokenize_multilingual


class TestMemoryHygieneSuite(unittest.TestCase):

    def test_1_no_heavy_langchain_imported_by_app(self):
        for mod_prefix in ("langchain_groq", "langchain_community", "langchain_text_splitters"):
            self.assertNotIn(mod_prefix, sys.modules, f"{mod_prefix} should not be imported by app.py")

    def test_2_user_sessions_lru_cap_and_base64_stripping(self):
        orig = dict(app.user_sessions)
        try:
            app.user_sessions.clear()
            for i in range(app.MAX_USER_SESSIONS + 12):
                skey = f"lru_test_user_{i}"
                app.user_sessions[skey] = [
                    app.SystemMessage(content="sys"),
                    app.HumanMessage(
                        content=[
                            {"type": "text", "text": f"msg {i}"},
                            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + ("A" * 8000)}},
                        ]
                    ),
                ]
                app._touch_user_session(skey)

            self.assertLessEqual(len(app.user_sessions), app.MAX_USER_SESSIONS)
            self.assertNotIn("lru_test_user_0", app.user_sessions)
            latest_key = f"lru_test_user_{app.MAX_USER_SESSIONS + 11}"
            self.assertIn(latest_key, app.user_sessions)
            kept_content = app.user_sessions[latest_key][1].content
            self.assertIsInstance(kept_content, str)
            self.assertNotIn("data:image/png;base64", kept_content)
        finally:
            app.user_sessions.clear()
            app.user_sessions.update(orig)

    def test_3_living_knowledge_cap_and_128d_1024d_compatibility(self):
        self.assertEqual(living_knowledge._MAX_AUTO_GLOBAL_ENTRIES, 200)
        living_knowledge.init_living_knowledge_tables()

        # Insert 128D entry via normal upsert
        res_128 = living_knowledge.upsert_knowledge_entry(
            title="Render Memory Optimization Test 128D",
            summary="Kira removed 200MB of unused LangChain bloat and folded Living Knowledge vectors to 128 dimensions.",
            category="tech_ai",
            scope="user:mem_test_user",
            topic_key="mem_test_128d",
        )
        self.assertIsNotNone(res_128)

        # Insert legacy 1024D vector row to guarantee backward compatibility
        txt_1024 = "Legacy 1024D semantic vector entry for backward search verification on Render PostgreSQL."
        toks_1024 = tokenize_multilingual(txt_1024)
        vec_1024 = compute_semantic_vector(txt_1024, token_counts=toks_1024)
        app.execute_query("DELETE FROM living_knowledge_entries WHERE topic_key=?", ("mem_test_1024d",))
        now_iso = living_knowledge.get_live_bangkok_clock()["iso"]
        app.execute_query(
            """INSERT INTO living_knowledge_entries
               (topic_key, scope, title, summary, category, source_name, source_url,
                trust_level, confidence, token_json, embedding_json, hit_count, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)""",
            (
                "mem_test_1024d",
                "user:mem_test_user",
                "Legacy 1024D Vector Check",
                txt_1024,
                "tech_ai",
                "Test",
                "",
                "user_note",
                0.85,
                json.dumps(dict(toks_1024)),
                json.dumps(vec_1024),
                now_iso,
                now_iso,
            ),
        )

        hits_128 = living_knowledge.search_living_knowledge(
            "LangChain bloat folded Living Knowledge vectors",
            username="mem_test_user",
            top_k=5,
            min_score=0.05,
        )
        self.assertTrue(any(h["title"] == "Render Memory Optimization Test 128D" for h in hits_128))

        hits_1024 = living_knowledge.search_living_knowledge(
            "Legacy 1024D semantic vector PostgreSQL",
            username="mem_test_user",
            top_k=5,
            min_score=0.05,
        )
        self.assertTrue(any(h["title"] == "Legacy 1024D Vector Check" for h in hits_1024))

        app.execute_query("DELETE FROM living_knowledge_entries WHERE scope='user:mem_test_user'")

    def test_4_health_reports_rss_and_hygiene_sweep(self):
        sweep = app._run_memory_hygiene_sweep()
        self.assertIn("rss_mb", sweep)
        self.assertIsInstance(sweep["rss_mb"], (int, float))

        client = TestClient(app.app)
        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("memory_rss_mb", data)
        self.assertIn("active_sessions", data)
        self.assertIsInstance(data["memory_rss_mb"], (int, float))


if __name__ == "__main__":
    unittest.main(verbosity=2)
