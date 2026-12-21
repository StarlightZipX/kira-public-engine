# -*- coding: utf-8 -*-
"""
Test Suite: Kira Living Heart Engine v1.0 (Balanced Natural Mode)
Tests affect classification, continuous mood decay, DB relationship persistence,
Discord prompt injection, LRU pruning, and /api/health telemetry.
"""
import asyncio
import sys
import time
import unittest
from unittest.mock import patch

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import app
import discord_bot
import kira_heart_engine
from fastapi.testclient import TestClient


class TestHeartEngineSuite(unittest.TestCase):

    def setUp(self):
        kira_heart_engine._mood_states.clear()
        kira_heart_engine._user_profiles.clear()
        kira_heart_engine._table_ready = False

    def test_1_affect_classification_balanced_modes(self):
        play = kira_heart_engine.analyze_user_affect("555 หมั่นไส้จังเลย แซวเล่นนะ")
        self.assertEqual(play["mode"], "playful_banter")

        emp = kira_heart_engine.analyze_user_affect("วันนี้เหนื่อยและเครียดมากเลย งานหนักไม่ไหวแล้ว")
        self.assertEqual(emp["mode"], "empathetic_warm")

        ana = kira_heart_engine.analyze_user_affect(
            "ช่วยวิเคราะห์ข้อดีข้อเสีย Redis กับ PostgreSQL",
            is_deep_analytical=True,
        )
        self.assertEqual(ana["mode"], "analytical_sharp")

        greet = kira_heart_engine.analyze_user_affect("หวัดดีตอนมืด")
        self.assertEqual(greet["mode"], "natural_chat")
        self.assertEqual(greet["user_emotion"], "friendly_greeting")

    def test_2_continuous_mood_updates_and_exponential_decay(self):
        t0 = 1_700_000_000.0
        play_affect = kira_heart_engine.analyze_user_affect("5555 ฮ่าๆ ตลกมาก")
        m1 = kira_heart_engine.update_mood_state("test_scope", play_affect, now=t0)
        self.assertGreater(m1["playfulness"], kira_heart_engine.BASELINE_MOOD["playfulness"])
        self.assertEqual(m1["turn_count"], 1)

        # Advance 2 half-lives (30 min) with neutral chat (0-ish delta) -> must decay back toward baseline
        neutral = {"mode": "natural_chat", "deltas": {"valence": 0, "energy": 0, "warmth": 0, "playfulness": 0}}
        m2 = kira_heart_engine.update_mood_state(
            "test_scope",
            neutral,
            now=t0 + kira_heart_engine.MOOD_HALF_LIFE_SECONDS * 2,
        )
        self.assertLess(
            abs(m2["playfulness"] - kira_heart_engine.BASELINE_MOOD["playfulness"]),
            abs(m1["playfulness"] - kira_heart_engine.BASELINE_MOOD["playfulness"]),
        )
        self.assertEqual(m2["turn_count"], 2)

    def test_3_relationship_profile_tiers_and_db_persistence_roundtrip(self):
        ukey = f"test_heart_user_{int(time.time() * 1000)}"
        try:
            for i in range(4):
                affect = kira_heart_engine.analyze_user_affect("555 ล้อเล่นนะ")
                prof = kira_heart_engine.update_user_profile(
                    ukey,
                    "AimeeTest",
                    "555 ล้อเล่นนะ",
                    affect,
                    persist=(i == 3),
                    db_executor=app.execute_query,
                )
            self.assertEqual(prof["familiarity_tier"], "getting_to_know")
            self.assertEqual(prof["vibe_style"], "playful")
            self.assertTrue(prof["prefers_brief"])

            # Clear RAM cache and verify reload from SQLite
            kira_heart_engine._user_profiles.clear()
            reloaded = kira_heart_engine.get_or_load_profile(ukey, db_executor=app.execute_query)
            self.assertEqual(reloaded["familiarity_turns"], 4)
            self.assertEqual(reloaded["playful_hits"], 4)
            self.assertEqual(reloaded["display_name"], "AimeeTest")
        finally:
            try:
                app.execute_query("DELETE FROM kira_heart_profiles WHERE user_key = ?", (ukey,))
            except Exception:
                pass

    def test_4_discord_query_injects_heart_context_and_preserves_analytical_mode(self):
        seen_histories = []

        async def mock_llm(history, preferred_model, ui_lang="th"):
            seen_histories.append(history)
            if len(seen_histories) == 1:
                return True, ["แนะนำใช้ PostgreSQL เพราะต้องการ ACID Transaction ครบถ้วนค่ะ"], ""
            return True, ["ฟันธงใช้ **PostgreSQL** ค่ะ เพราะ ACID Compliance สำคัญที่สุดสำหรับระบบการเงิน"], ""

        with patch.object(app, "_decide_search", return_value=""), \
             patch.object(app, "_perform_autonomous_deep_search", return_value=("", [])), \
             patch.object(app, "_try_all_keys_and_models", side_effect=mock_llm), \
             patch.object(kira_heart_engine, "persist_user_profile", return_value=True):
            reply = asyncio.run(
                discord_bot.query_kira_engine(
                    "วิเคราะห์ข้อดีข้อเสีย PostgreSQL กับ MongoDB สำหรับงานการเงิน",
                    author_name="Alice",
                    channel_id=7701,
                    author_id=4401,
                )
            )

        self.assertEqual(len(seen_histories), 2)
        self.assertIn("PostgreSQL", reply)
        first_prompt = "\n".join(str(getattr(m, "content", "")) for m in seen_histories[0])
        self.assertIn("[Kira Living Heart & Natural Presence — Balanced Mode]", first_prompt)
        self.assertIn("analytical_sharp", first_prompt)
        # Must NOT leak raw numeric float mood stats inside the directive
        self.assertNotIn("valence=", first_prompt)
        self.assertNotIn("playfulness=", first_prompt)

    def test_5_health_exposes_heart_engine_and_lru_pruning_works(self):
        for i in range(15):
            kira_heart_engine.update_mood_state(f"scope_{i}", {"mode": "natural_chat", "deltas": {}})
        counts = kira_heart_engine.prune_heart_caches(max_moods=5, max_profiles=5)
        self.assertLessEqual(counts["moods"], 5)

        client = TestClient(app.app)
        resp = client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("heart_engine", data)
        he = data["heart_engine"]
        self.assertTrue(he["active"])
        self.assertEqual(he["preset"], "balanced_natural")
        self.assertIn("discord", he["enabled_channels"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
