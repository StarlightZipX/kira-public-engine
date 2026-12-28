# -*- coding: utf-8 -*-
"""
Test Suite: Kira 2027 Phase 1 — Modular Architecture & Legacy Bloat Pruning
Verifies:
1. core.db and 5 modular domain routers import & mount cleanly
2. /api/health reports healthy + architecture.phase == '2027-phase-1-modular'
3. Pruned legacy endpoints return 404
4. Kept core & Boss-preserved endpoints (Receipts, RMBG modal, Study, Billing, LINE, PDPA Export) stay intact
5. app.py line count trimmed cleanly from 13,751 lines
"""
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import app
import core.db
import routers.billing
import routers.line_oa
import routers.receipts
import routers.share
import routers.study
from fastapi.testclient import TestClient


class TestPhase1ModularSuite(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app.app)

    def test_1_health_reports_phase1_modular_architecture(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["status"], "healthy")
        arch = data.get("architecture") or {}
        self.assertEqual(arch.get("phase"), "2027-phase-1-modular")
        for rname in ("study", "receipts", "billing", "share", "line_oa"):
            self.assertIn(rname, arch.get("routers", []))

    def test_2_pruned_legacy_endpoints_return_404(self):
        for path in (
            "/api/tasks",
            "/api/intake/qr.svg",
            "/api/notifications",
            "/api/agent/history",
            "/api/ollama/status",
            "/api/mcp/servers",
            "/api/vault/items",
            "/api/privacy/sovereign-status",
        ):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 404, f"Expected 404 for pruned endpoint {path}, got {r.status_code}")

    def test_3_kept_endpoints_return_200(self):
        for path in (
            "/api/receipts/history?username=guest",
            "/api/study/history?username=student",
            "/api/subscription/plans",
            "/api/line/webhook",
            "/api/privacy/export-data?username=guest",
        ):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, f"Expected 200 for kept endpoint {path}, got {r.status_code}")

    def test_4_boss_preserved_tools_and_no_dead_home_calls(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        html = home.text
        # Kept per Boss directive
        self.assertIn("btn-tools-receipt-helper", html)
        self.assertIn("receipt-helper-modal", html)
        self.assertIn("btn-tools-rmbg", html)
        self.assertIn("rmbg-modal", html)
        # No automatic QR SVG request on page load
        self.assertNotIn('src="/api/intake/qr.svg"', html)

    def test_5_app_py_trimmed_and_db_failover_still_works(self):
        app_path = os.path.join(os.path.dirname(__file__), "app.py")
        with open(app_path, encoding="utf-8") as f:
            line_count = sum(1 for _ in f)
        self.assertLess(line_count, 10200, f"Expected trimmed app.py (< 10200 lines), got {line_count}")

        fake_pg = MagicMock()
        fake_pg.connect.side_effect = RuntimeError("pg down (simulated)")
        with patch.object(app, "USE_POSTGRES", True), \
             patch.object(app, "psycopg2", fake_pg, create=True), \
             patch.object(app, "_PG_FAILOVER_UNTIL", 0.0), \
             patch.object(app, "_SQLITE_FALLBACK_ACTIVE", False), \
             patch.object(app, "_SQLITE_FALLBACK_READY", False):
            res = app.execute_query("SELECT 1", fetch="one")
            self.assertEqual(res, (1,))
            self.assertTrue(app._SQLITE_FALLBACK_ACTIVE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
