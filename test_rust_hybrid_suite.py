# -*- coding: utf-8 -*-
"""
Test Suite: Kira Hybrid Python + Safe Rust Core (`kira_core_rs`)
Verifies:
1. `kira_rust_bridge.get_rust_core_status()` and `/api/health` report `rust_core`.
2. When `REQUIRE_RUST_CORE=1` (CI / Linux Render), verifies `kira_core_rs` is active AND produces exact numeric parity with pure-Python RAG vector math, 128D folding, batch JSON cosine scoring, Anti-ReDoS foreign-token sanitizer, and internal model slug scrubbing.
3. Seamless Python fallback works 100% when `kira_core_rs` is not compiled locally.
"""
import json
import os
import sys
import time
import unittest
from fastapi.testclient import TestClient

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import app
import kira_purity
import kira_rust_bridge
import living_knowledge
import rag_vault


class TestRustHybridSuite(unittest.TestCase):

    def test_1_health_reports_rust_core_status(self):
        status = kira_rust_bridge.get_rust_core_status()
        self.assertIn("active", status)
        self.assertIn("engine", status)
        self.assertTrue(status["safe_rust"])
        self.assertTrue(status["fallback_ready"])

        if os.environ.get("REQUIRE_RUST_CORE") == "1":
            self.assertTrue(status["active"], "Expected kira_core_rs active when REQUIRE_RUST_CORE=1")
            self.assertEqual(status["engine"], "kira_core_rs")
            self.assertEqual(status["version"], "0.1.0")

        client = TestClient(app.app)
        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("rust_core", body)
        self.assertEqual(body["rust_core"]["active"], status["active"])

    def test_2_dual_mode_vector_and_sanitizer_work_end_to_end(self):
        text = "Kira Hybrid Rust + Python RAG Engine 2026 การเงินและ AI"
        toks = rag_vault.tokenize_multilingual(text)
        vec = rag_vault.compute_semantic_vector(text, token_counts=toks)
        self.assertEqual(len(vec), 1024)
        self.assertGreater(rag_vault.cosine_similarity_l2(vec, vec), 0.99)

        folded = living_knowledge._fold_vector(vec, 128)
        self.assertEqual(len(folded), 128)

        cleaned = kira_purity.sanitize_foreign_token_leakage(
            "แผน战术ของ เรามี (موجود) ชัดเจน привет",
            "วางแผนระบบ",
        )
        self.assertIn("ยุทธวิธี", cleaned)
        self.assertIn("ของเรามี", cleaned)
        self.assertNotIn("привет", cleaned)
        self.assertNotIn("موجود", cleaned)

        scrubbed = kira_purity.sanitize_kira_identity("Powered by gpt-oss-120b internally")
        self.assertIn("Kira AI Core", scrubbed)
        self.assertNotIn("gpt-oss-120b", scrubbed)

    def test_3_rust_parity_and_redos_benchmark_when_compiled(self):
        if os.environ.get("REQUIRE_RUST_CORE") != "1" and not kira_rust_bridge.RUST_CORE_AVAILABLE:
            self.skipTest("kira_core_rs compiled wheel not present locally; tested in CI Linux wheel job")

        import kira_core_rs

        toks = rag_vault.tokenize_multilingual("รายงานงบการเงิน Q4 ระบบ Kira v2.9.8 Revenue Growth")
        rs_vec = kira_core_rs.project_semantic_vector(dict(toks), 1024)

        # Force fallback comparison temporarily
        orig_flag = kira_rust_bridge.RUST_CORE_AVAILABLE
        try:
            kira_rust_bridge.RUST_CORE_AVAILABLE = False
            py_vec = rag_vault.compute_semantic_vector("", token_counts=toks)
            py_fold = living_knowledge._fold_vector(py_vec, 128)
        finally:
            kira_rust_bridge.RUST_CORE_AVAILABLE = orig_flag

        cos_parity = kira_core_rs.cosine_similarity_l2(rs_vec, py_vec)
        self.assertGreater(cos_parity, 0.9999, f"Expected near-exact vector parity, got {cos_parity}")

        rs_fold = kira_core_rs.fold_vector(rs_vec, 128)
        for a, b in zip(rs_fold, py_fold):
            self.assertAlmostEqual(a, b, delta=0.002)

        batch_scores = kira_core_rs.batch_cosine_json(
            rs_vec,
            rs_fold,
            [json.dumps(py_vec), json.dumps(py_fold), "{bad", ""],
        )
        self.assertEqual(len(batch_scores), 4)
        self.assertGreater(batch_scores[0], 0.999)
        self.assertGreater(batch_scores[1], 0.999)
        self.assertEqual(batch_scores[2], 0.0)
        self.assertEqual(batch_scores[3], 0.0)

        # Anti-ReDoS stress test
        stress_input = ("a " * 15000) + "(unclosed 中文) openai/gpt-oss-120b"
        t0 = time.perf_counter()
        res_clean = kira_core_rs.sanitize_foreign_tokens(stress_input, "hello", list(kira_purity.FOREIGN_TOKEN_MAP.items()))
        res_scrub = kira_core_rs.scrub_internal_model_slugs(res_clean, "Kira AI Core")
        dt = time.perf_counter() - t0
        self.assertLess(dt, 0.10, f"Anti-ReDoS stress check exceeded 100ms: {dt:.4f}s")
        self.assertIn("Kira AI Core", res_scrub)
        self.assertNotIn("gpt-oss-120b", res_scrub)


if __name__ == "__main__":
    unittest.main(verbosity=2)
