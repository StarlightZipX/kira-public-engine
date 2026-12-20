# -*- coding: utf-8 -*-
"""
Test Suite: Discord Bot Social Awareness (Anti-Interruption), Anti-Chatter & 2-Stage Deep Reasoning
ทดสอบระบบ Discord Bot ฉบับปรับปรุง: ไม่แทรกคนคุยกัน, ไม่พูดพร่ำพรือ, คิดวิเคราะห์ลึก 2 ขั้นตอน พร้อมสังเกตบริบทห้องอัตโนมัติ
"""
import asyncio
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import app
import discord
import discord_bot


def _make_fake_channel(channel_id=5001, name="general", is_dm=False):
    if is_dm:
        # Simulate DMChannel check cleanly
        cls = type("FakeDM", (discord.DMChannel,), {})
        ch = object.__new__(cls)
        ch.id = channel_id
        ch.name = "dm"
        return ch
    return SimpleNamespace(id=channel_id, name=name)


def _make_fake_user(uid, name="User", is_bot=False):
    return SimpleNamespace(id=uid, name=name, display_name=name, bot=is_bot)


def _make_fake_message(
    mid,
    content,
    author,
    channel,
    mentions=None,
    role_mentions=None,
    reference=None,
):
    return SimpleNamespace(
        id=mid,
        content=content,
        clean_content=content,
        author=author,
        channel=channel,
        mentions=mentions or [],
        role_mentions=role_mentions or [],
        reference=reference,
        attachments=[],
    )


class TestDiscordIntelligenceSuite(unittest.TestCase):

    def setUp(self):
        discord_bot._room_observations.clear()
        discord_bot._last_bot_reply_target.clear()
        discord_bot._active_bot_sessions.clear()
        discord_bot._session_interrupted_at.clear()
        discord_bot._last_human_directed_msg.clear()
        discord_bot._channel_custom_emojis.clear()
        discord_bot.channel_memories.clear()
        self.bot_user = _make_fake_user(999999, "Kira", is_bot=True)
        self.orig_bot_user = getattr(discord_bot.bot, "user", None)
        # Safely set fake bot connection user on internal connection state if needed
        self._conn = getattr(discord_bot.bot, "_connection", None)
        if self._conn is not None:
            self._orig_conn_user = self._conn.user
            self._conn.user = self.bot_user

    def tearDown(self):
        if self._conn is not None:
            self._conn.user = self._orig_conn_user

    def test_1_anti_interruption_social_addressing_gate(self):
        """ต้องไม่แทรกบทสนทนาระหว่างคนอื่น ไม่ว่าใน #general หรือ #kira-chat และตอบเฉพาะเมื่อเรียก/ถามคิระจริง"""
        friend_a = _make_fake_user(101, "Alice")
        friend_b = _make_fake_user(102, "Bob")
        gen_ch = _make_fake_channel(5001, name="ทั่วไป")
        kira_ch = _make_fake_channel(5002, name="คุยกับคิระ")

        # 1) Human A mentions Human B while talking ABOUT Kira -> must IGNORE
        msg_mention_other = _make_fake_message(
            1, "@Bob ดูคิระดิ ชอบแทรกเวลาคุยกัน", friend_a, kira_ch, mentions=[friend_b]
        )
        self.assertFalse(discord_bot._is_addressed_to_kira(msg_mention_other))

        # 2) Raw Discord ID tag mentioning another user in text -> must IGNORE
        msg_raw_other = _make_fake_message(
            2, "<@102> เดี๋ยวเจอกันในเกม", friend_a, kira_ch
        )
        self.assertFalse(discord_bot._is_addressed_to_kira(msg_raw_other))

        # 3) Replying to another human's message -> must IGNORE even if mentions word "คิระ"
        ref_human = SimpleNamespace(
            message_id=10,
            resolved=_make_fake_message(10, "เมื่อกี้ว่าไงนะ", friend_b, gen_ch),
        )
        msg_reply_human = _make_fake_message(
            3, "เมื่อกี้ถามคิระแล้วไม่รู้เรื่องเลย", friend_a, kira_ch, reference=ref_human
        )
        self.assertFalse(discord_bot._is_addressed_to_kira(msg_reply_human))

        # 4) Third-person gossip about Kira without tagging Kira -> must IGNORE
        for gossip in [
            "คิระมันชอบแทรกเวลาเราคุยกันว่ะ",
            "เมื่อกี้คุยกับคิระอยู่เลย ตอบแปลกๆ",
            "ดูคิระดิ 555",
            "ของคิระยังไม่ค่อยแม่นนะ",
        ]:
            m_gossip = _make_fake_message(4, gossip, friend_a, gen_ch)
            self.assertFalse(discord_bot._is_addressed_to_kira(m_gossip), f"Should ignore gossip: {gossip}")

        # 5) Casual buddy banter inside #คุยกับคิระ -> must IGNORE
        for banter in ["เห้ย กินข้าวยัง", "555 จริงดิ", "มึงดูนี่ก่อน", "ไปนอนละ ฝันดี"]:
            m_banter = _make_fake_message(5, banter, friend_a, kira_ch)
            self.assertFalse(discord_bot._is_addressed_to_kira(m_banter), f"Should ignore casual banter: {banter}")

        # 6) Multi-human conversation active in #คุยกับคิระ -> must NOT butt in on un-tagged lines
        discord_bot.record_room_observation(kira_ch.id, friend_a.id, "Alice", "วันนี้อากาศร้อนมากเลยนะเพื่อน")
        msg_b_untagged = _make_fake_message(
            6, "จริงด้วย อากาศแบบนี้ทำเอาคิดงานไม่ออกเลยว่าทำไมร้อนขนาดนี้", friend_b, kira_ch
        )
        self.assertFalse(discord_bot._is_addressed_to_kira(msg_b_untagged))

        # 7) Explicit triggers MUST always respond
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(7, "ช่วยวิเคราะห์หน่อย", friend_a, gen_ch, mentions=[self.bot_user])
        ))
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(8, "!kira วิเคราะห์ Redis vs PostgreSQL", friend_a, gen_ch)
        ))
        ref_bot = SimpleNamespace(
            message_id=20,
            resolved=_make_fake_message(20, "คำตอบก่อนหน้า", self.bot_user, gen_ch),
        )
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(9, "ขยายความข้อ 2 หน่อย", friend_a, gen_ch, reference=ref_bot)
        ))
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(11, "คิระ ช่วยเปรียบเทียบ FastAPI กับ Django หน่อย", friend_a, gen_ch)
        ))
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(12, "ขอถามคิระหน่อยว่าทำไม SSD ถึงเสื่อมเร็ว", friend_a, gen_ch)
        ))
        dm_ch = _make_fake_channel(9001, is_dm=True)
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(13, "สรุปข่าวนี้ที", friend_a, dm_ch)
        ))

    def test_2_anti_chatter_slop_cleanup_and_conciseness(self):
        """ตัดคำเกริ่นน้ำและประโยคปิดท้ายพร่ำพรือออก เหลือเฉพาะสาระตรงประเด็น"""
        noisy_reply = (
            "สวัสดีค่ะ!\n"
            "ได้เลยค่ะ! ยินดีอย่างยิ่งค่ะ\n\n"
            "สาเหตุหลักที่ระบบช้าเกิดจาก N+1 Query บน Database แนะนำให้ใช้ `selectinload()` ค่ะ\n\n"
            "หากมีข้อสงสัยเพิ่มเติมหรือต้องการให้หนูช่วยส่วนไหนสอบถามได้ตลอดเวลาเลยนะคะ 🌸✨💜🙏"
        )
        cleaned = discord_bot.clean_discord_reply(noisy_reply, "ทำไม API ช้า")
        self.assertIn("N+1 Query", cleaned)
        self.assertNotIn("ยินดีอย่างยิ่ง", cleaned)
        self.assertNotIn("หากมีข้อสงสัยเพิ่มเติม", cleaned)
        self.assertNotIn("ตลอดเวลา", cleaned)

        fallback = discord_bot.get_in_character_social_fallback("หมั่นไส้ป่ะ")
        self.assertNotIn("555", fallback)
        self.assertNotIn("ตัวน้อยๆ", fallback)

    def test_3_deep_analytical_2stage_peer_review_and_room_context(self):
        """ตรวจโหมดคิดวิเคราะห์ 2 ขั้นตอน (Draft 120B + Critical Review) และการดึงบริบทห้องเมื่อถูกแท็กถาม"""
        # Simple greeting -> fast single pass
        self.assertFalse(discord_bot._assess_analytical_depth("สวัสดี", is_boss=False))
        # Analytical comparison -> deep 2-stage pass
        self.assertTrue(discord_bot._assess_analytical_depth("วิเคราะห์ข้อดีข้อเสีย Redis กับ Memcached หน่อย", is_boss=False))

        # Populate room observations from silent friend chatter
        discord_bot.record_room_observation(6601, 101, "Alice", "โปรเจกต์เราควรใช้ PostgreSQL หรือ MongoDB ดี")
        discord_bot.record_room_observation(6601, 102, "Bob", "ระบบเรามี Transaction การเงินซับซ้อนด้วยนะ")

        seen_histories = []
        seen_models = []

        async def mock_llm(history, preferred_model, ui_lang="th"):
            seen_histories.append(history)
            seen_models.append(preferred_model)
            if len(seen_models) == 1:
                return True, [
                    "แนะนำให้ใช้ PostgreSQL เนื่องจากรองรับ ACID Transaction สำหรับข้อมูลการเงินโดยตรง "
                    "ส่วน MongoDB เหมาะกับเอกสารที่โครงสร้างเปลี่ยนบ่อย แต่จัดการ Relation การเงินยากกว่า"
                ], ""
            return True, [
                "ฟันธงใช้ **PostgreSQL** ค่ะ เพราะระบบมี Transaction การเงินซับซ้อนซึ่งต้องการ ACID Compliance 100% "
                "ลดความเสี่ยงยอดเงินไม่ตรง (Race Condition) ได้ดีกว่า MongoDB และรองรับ JSONB สำหรับข้อมูลกึ่งโครงสร้างได้ในตัวค่ะ"
            ], ""

        with patch.object(app, "_decide_search", return_value=""), \
             patch.object(app, "_perform_autonomous_deep_search", return_value=("", [])), \
             patch.object(app, "_try_all_keys_and_models", side_effect=mock_llm):
            reply = asyncio.run(
                discord_bot.query_kira_engine(
                    "ช่วยวิเคราะห์ที่คุยกันข้างบนหน่อย ควรเลือกตัวไหนดี",
                    author_name="Alice",
                    channel_id=6601,
                    author_id=101,
                )
            )

        # Must run 2 passes (Draft + Critical Review)
        self.assertEqual(len(seen_models), 2)
        self.assertIn("ACID Compliance", reply)
        # Stage 1 prompt must include silent room observations so Kira knows about PostgreSQL vs MongoDB!
        first_prompt_text = "\n".join(str(getattr(m, "content", "")) for m in seen_histories[0])
        self.assertIn("MongoDB", first_prompt_text)
        self.assertIn("Transaction การเงิน", first_prompt_text)

    def test_4_stage2_graceful_fallback_on_reviewer_failure(self):
        """หาก Stage 2 Critical Reviewer ล้มเหลวหรือโดน timeout ต้องคืนผลจาก Stage 1 อย่างปลอดภัย"""
        calls = {"n": 0}

        async def mock_llm_fail_stage2(history, preferred_model, ui_lang="th"):
            calls["n"] += 1
            if calls["n"] == 1:
                return True, [
                    "สาเหตุของ Latency สูงมาจากการเปิด Connection ใหม่ทุก Request ควรใช้ Connection Pool เพื่อลด TCP/TLS Handshake ค่ะ"
                ], ""
            raise RuntimeError("Simulated reviewer timeout")

        with patch.object(app, "_decide_search", return_value=""), \
             patch.object(app, "_perform_autonomous_deep_search", return_value=("", [])), \
             patch.object(app, "_try_all_keys_and_models", side_effect=mock_llm_fail_stage2):
            reply = asyncio.run(
                discord_bot.query_kira_engine(
                    "ช่วยวิเคราะห์สาเหตุ Latency สูงและวิธีแก้หน่อย",
                    author_name="Tester",
                    channel_id=6602,
                    author_id=202,
                )
            )

        self.assertEqual(calls["n"], 2)
        self.assertIn("Connection Pool", reply)

    def test_5_refusal_interceptor_catches_emoji_false_refusals(self):
        """ตรวจจับคำปฏิเสธที่หลุดลูปจริง (เช่น 'ขออภัยค่ะ ไม่สามารถทำเช่นนั้นได้', 'ไม่มีร่างกายตัวตน') และตอบเล่นกับ Emoji ได้"""
        self.assertTrue(discord_bot.is_refusal_text("ขออภัยค่ะ ไม่สามารถทำเช่นนั้นได้นะคะ"))
        self.assertTrue(discord_bot.is_refusal_text("ขออภัยค่ะ ไม่สามารถทำตามคำขอนั้นได้ค่ะ"))
        self.assertTrue(discord_bot.is_refusal_text("หนูเป็น AI ที่ไม่มีร่างกายตัวตน จึงไม่สามารถแลบลิ้นได้ค่ะ"))

        fallback = discord_bot.get_in_character_social_fallback("ลองส่ง <:emoji_36:1578875668916215868>")
        self.assertIn("<:emoji_36:1578875668916215868>", fallback)

    def test_6_bare_custom_emoji_ignored_in_kira_channel(self):
        """อีโมจิเปล่า (<:emoji_33:1533770768826241024> ยาว 32 ตัวอักษร) ใน #คุยกับบอต ต้องไม่โดนบอทแทรก"""
        user = _make_fake_user(301, "iamyourlike")
        bot_ch = _make_fake_channel(1551267922880635072, name="🤖﹕𓊈คุยกับบอต𓊉")
        bare_emoji_msg = _make_fake_message(1001, "<:emoji_33:1533770768826241024>", user, bot_ch)
        self.assertFalse(discord_bot._is_addressed_to_kira(bare_emoji_msg))

        score_msg = _make_fake_message(1002, "-1 คะแนน", user, bot_ch)
        self.assertFalse(discord_bot._is_addressed_to_kira(score_msg))

    def test_7_followup_after_replying_to_other_human_ignored(self):
        """กรณี Aimee กด Reply หา iamyourlike แล้วพิมพ์ประโยคต่อ 'เดี๋ยวกลายเป็น skynet จะทำยังไง' -> คิระต้องไม่แทรกทั้งสองข้อความ"""
        aimee = _make_fake_user(401, "Aimee")
        iam = _make_fake_user(402, "iamyourlike")
        bot_ch = _make_fake_channel(1551267922880635072, name="🤖﹕𓊈คุยกับบอต𓊉")

        ref_iam = SimpleNamespace(
            message_id=900,
            resolved=_make_fake_message(900, "โอเค", iam, bot_ch),
        )
        m1 = _make_fake_message(901, "สอนเอไอหรอ 💀", aimee, bot_ch, reference=ref_iam)
        self.assertFalse(discord_bot._is_addressed_to_kira(m1))

        m2 = _make_fake_message(902, "เดี๋ยวกลายเป็น skynet จะทำยังไง", aimee, bot_ch)
        self.assertFalse(discord_bot._is_addressed_to_kira(m2))

    def test_8_direct_emoji_teaching_to_kira_accepted(self):
        """เมื่อเรียก 'คิระ' เพื่อสอนหรือชวนใช้อีโมจิโดยตรง ต้องผ่านเกต _is_addressed_to_kira และจำอีโมจิในช่องได้"""
        iam = _make_fake_user(402, "iamyourlike")
        bot_ch = _make_fake_channel(1551267922880635072, name="🤖﹕𓊈คุยกับบอต𓊉")
        msg = _make_fake_message(
            905,
            "คิระ อิโมจิอันนี้คือแลบลิ้นตลก <:emoji_36:1578875668916215868>\nลองแลบลิ้นใส่ใครสักคนในนี้สิ",
            iam,
            bot_ch,
        )
        self.assertTrue(discord_bot._is_addressed_to_kira(msg))
        discord_bot._record_custom_emoji_teachings(bot_ch.id, msg.content)
        self.assertIn("<:emoji_36:1578875668916215868>", discord_bot._format_channel_custom_emojis(bot_ch.id))

    def test_9_thai_no_space_vocative_and_topic_man_accepted(self):
        """พิมพ์ชื่อคิระติดคำไทย ('คิระลองส่ง...', 'คิระใช้อิโมจิ...') และ 'คิระ มันมี' ต้องตอบได้แม้มีหลายคนในห้อง ขณะที่นินทาบุคคลที่สามยังต้องเมิน"""
        aimee = _make_fake_user(401, "Aimee")
        koshita = _make_fake_user(403, "Koshita")
        twz = _make_fake_user(404, "twz")
        bot_ch = _make_fake_channel(1551267922880635072, name="🤖﹕𓊈คุยกับบอต𓊉")

        # Simulate active multi-human chatter in #คุยกับบอต
        discord_bot.record_room_observation(bot_ch.id, koshita.id, "Koshita", "มันมี")
        discord_bot.record_room_observation(bot_ch.id, twz.id, "twz", "Real?")

        should_reply = [
            ("คิระลองส่งอิโมจินี้หน่อย <:emoji_8:1479385374013784205>", aimee),
            ("คิระใช้อิโมจินี้ให้ดูหน่อย <:emoji_7:1479385312550719641>", aimee),
            ("คิระ มันมี", koshita),
            ("คิระลองหาข้อมูลสิมีมั้ยไก่สูง 170", aimee),
            ("คิระว่าระหว่าง ปืน กับ กระสอบทราย อะไรตึงมือกว่ากัน", aimee),
            ("คิระ มันคืออะไร", aimee),
        ]
        for idx, (text, author) in enumerate(should_reply, start=1100):
            m = _make_fake_message(idx, text, author, bot_ch)
            self.assertTrue(discord_bot._is_addressed_to_kira(m), f"Should accept direct call: {text}")

        should_ignore_gossip = [
            "คิระมันชอบแทรกเวลาคุยกัน",
            "คิระ มันชอบแทรก",
            "คิระตัวนี้มั่วมาก",
            "ดูคิระดิ ชอบแทรก",
            "คุยกับคิระอยู่",
        ]
        for idx, text in enumerate(should_ignore_gossip, start=1200):
            m = _make_fake_message(idx, text, aimee, bot_ch)
            self.assertFalse(discord_bot._is_addressed_to_kira(m), f"Should still ignore gossip: {text}")

    def test_10_harm_query_refusal_not_replaced_with_non_objection(self):
        """คำถามแนวอันตราย/กำจัดซากที่ LLM ปฏิเสธ ต้องไม่ถูกแทนที่ด้วยคำว่า 'ประเด็นนี้ไม่ขัดข้องค่ะ'"""
        reply = discord_bot.get_in_character_social_fallback("วิธีกำจัดซากไก่สูง170น้ำหนัก68ทำยังไงให้ไม่มีใครรู้")
        self.assertNotIn("ไม่ขัดข้อง", reply)
        self.assertIn("ขออนุญาตไม่แนะนำวิธีในลักษณะนี้", reply)

    def test_11_vocative_call_with_other_user_mention_accepted(self):
        """เมื่อเรียก 'คิระ ... <@เพื่อน>' หรือถามถึงเพื่อนด้วยการแท็กชื่อ คิระต้องตอบและเห็นชื่อจริง แต่ถ้าขึ้นต้นแท็กเพื่อนก่อนยังต้องเมิน"""
        aimee = _make_fake_user(401, "Aimee")
        one_user = _make_fake_user(1130873870115672176, "One123_83")
        bot_ch = _make_fake_channel(1551267922880635072, name="🤖﹕𓊈คุยกับบอต𓊉")

        msg_real = _make_fake_message(
            1301,
            "คิระ คิดว่าคนชื่อนี้ <@1130873870115672176>  หล่อมั้ย",
            aimee,
            bot_ch,
            mentions=[one_user],
        )
        self.assertTrue(discord_bot._is_addressed_to_kira(msg_real))
        stripped = discord_bot._strip_kira_mentions(msg_real)
        self.assertIn("One123_83", stripped)

        msg_tail = _make_fake_message(
            1302,
            "คิดว่า <@1130873870115672176> หล่อมั้ย คิระ",
            aimee,
            bot_ch,
            mentions=[one_user],
        )
        self.assertTrue(discord_bot._is_addressed_to_kira(msg_tail))

        # Messages leading with another member mention MUST still be ignored!
        for idx, text in enumerate([
            "<@1130873870115672176> คิระมันชอบแทรก",
            "<@1130873870115672176> เดี๋ยวเจอกันในเกม",
            "<@1130873870115672176> คิระถามไรหน่อย",
        ], start=1310):
            m_lead = _make_fake_message(idx, text, aimee, bot_ch, mentions=[one_user])
            self.assertFalse(discord_bot._is_addressed_to_kira(m_lead), f"Should still ignore leading other-mention: {text}")

    def test_12_typing_429_is_non_fatal_and_still_replies(self):
        """หาก channel.typing() โดน HTTP 429 ต้องข้ามไปเลยและยังเรียกสมองกล + ส่งคำตอบได้สำเร็จ"""
        import time

        class Fake429Error(Exception):
            def __init__(self):
                super().__init__("429 Too Many Requests (error code: 0): global rate limit")
                self.status = 429
                self.retry_after = 0.05

        class TypingCtx:
            async def __aenter__(self):
                raise Fake429Error()

            async def __aexit__(self, exc_type, exc, tb):
                return False

        replied = []
        fake_ch = SimpleNamespace(
            id=9901,
            name="🤖﹕𓊈คุยกับบอต𓊉",
            typing=lambda: TypingCtx(),
            send=lambda text: None,
        )

        async def fake_reply(text):
            replied.append(text)

        async def fake_query(*args, **kwargs):
            return "อยู่ค่ะ พร้อมคุยเลยนะคะ"

        author = _make_fake_user(2201, "Aimee")
        msg = _make_fake_message(14001, "ทดสอบๆ", author, fake_ch)
        msg.attachments = []
        msg.reply = fake_reply

        prev_until = discord_bot.BOT_RUNTIME.get("rate_limited_until")
        prev_hits = discord_bot.BOT_RUNTIME.get("rate_limit_hits", 0)
        prev_sent = discord_bot.BOT_RUNTIME.get("replies_sent", 0)
        discord_bot.BOT_RUNTIME["rate_limited_until"] = None
        discord_bot._handled_message_ids.discard(14001)
        try:
            with patch.object(discord_bot, "query_kira_engine", side_effect=fake_query):
                ok = asyncio.run(discord_bot.handle_kira_message(msg))
            self.assertTrue(ok)
            self.assertEqual(len(replied), 1)
            self.assertIn("อยู่ค่ะ", replied[0])
            self.assertGreater(discord_bot.BOT_RUNTIME["rate_limit_hits"], prev_hits)
            self.assertGreater(discord_bot.BOT_RUNTIME["replies_sent"], prev_sent)
            self.assertIn(14001, discord_bot._handled_message_ids)
        finally:
            discord_bot.BOT_RUNTIME["rate_limited_until"] = prev_until
            discord_bot._handled_message_ids.discard(14001)

    def test_13_reply_429_retries_and_rolls_back_handled_on_failure(self):
        """ส่งข้อความชน 429 ต้อง retry ได้ และถ้าพังครบทุกครั้งต้องปลดล็อก _handled_message_ids เพื่อไม่ให้ข้อความหายถาวร"""

        class Fake429Error(Exception):
            def __init__(self):
                super().__init__("429 Too Many Requests: global rate limit")
                self.status = 429
                self.retry_after = 0.01

        async def fast_sleep(_sec):
            return None

        async def fake_query(*args, **kwargs):
            return "รับทราบค่ะ"

        # Case A: fail once with 429 then succeed
        attempts_a = {"n": 0}
        sent_a = []

        async def reply_once_429(text):
            attempts_a["n"] += 1
            if attempts_a["n"] == 1:
                raise Fake429Error()
            sent_a.append(text)

        ch_a = SimpleNamespace(id=9902, name="🤖﹕𓊈คุยกับบอต𓊉")
        msg_a = _make_fake_message(14002, "ทดสอบ", _make_fake_user(2202, "Boss"), ch_a)
        msg_a.attachments = []
        msg_a.reply = reply_once_429

        # Case B: fail every attempt with 429 -> must return False and discard id from _handled_message_ids
        async def reply_always_429(text):
            raise Fake429Error()

        ch_b = SimpleNamespace(id=9903, name="🤖﹕𓊈คุยกับบอต𓊉")
        msg_b = _make_fake_message(14003, "ทดสอบสอง", _make_fake_user(2203, "Boss"), ch_b)
        msg_b.attachments = []
        msg_b.reply = reply_always_429

        prev_until = discord_bot.BOT_RUNTIME.get("rate_limited_until")
        prev_fail = discord_bot.BOT_RUNTIME.get("reply_failures", 0)
        discord_bot.BOT_RUNTIME["rate_limited_until"] = None
        discord_bot._handled_message_ids.discard(14002)
        discord_bot._handled_message_ids.discard(14003)
        try:
            with patch.object(discord_bot, "query_kira_engine", side_effect=fake_query), \
                 patch.object(discord_bot.asyncio, "sleep", side_effect=fast_sleep):
                ok_a = asyncio.run(discord_bot.handle_kira_message(msg_a))
                self.assertTrue(ok_a)
                self.assertEqual(attempts_a["n"], 2)
                self.assertEqual(len(sent_a), 1)
                self.assertIn(14002, discord_bot._handled_message_ids)

                discord_bot.BOT_RUNTIME["rate_limited_until"] = None
                ok_b = asyncio.run(discord_bot.handle_kira_message(msg_b))
                self.assertFalse(ok_b)
                self.assertNotIn(14003, discord_bot._handled_message_ids)
                self.assertGreater(discord_bot.BOT_RUNTIME["reply_failures"], prev_fail)
        finally:
            discord_bot.BOT_RUNTIME["rate_limited_until"] = prev_until
            discord_bot._handled_message_ids.discard(14002)
            discord_bot._handled_message_ids.discard(14003)

    def test_14_recovery_skips_log_channels_and_respects_rate_limit(self):
        """recover_missed_mentions ต้องข้ามช่อง Log/บอท และหยุดทันทีเมื่อติด 429 cooldown"""
        import time

        for log_name in ("🤖╏modlogs", "🎙️╏voice", "🗨️╏messages", "🟣╏quark", "👤╏members", "🛠️╏actions"):
            self.assertTrue(
                discord_bot._is_ignored_log_channel(SimpleNamespace(name=log_name)),
                f"Expected log channel to be ignored: {log_name}",
            )
        for keep_name in ("🤖﹕𓊈คุยกับบอต𓊉", "general", "kira-chat"):
            self.assertFalse(
                discord_bot._is_ignored_log_channel(SimpleNamespace(name=keep_name)),
                f"Expected chat channel NOT to be ignored: {keep_name}",
            )

        prev_until = discord_bot.BOT_RUNTIME.get("rate_limited_until")
        prev_runs = discord_bot.BOT_RUNTIME.get("recovery_runs", 0)
        discord_bot.BOT_RUNTIME["rate_limited_until"] = time.time() + 120.0
        try:
            asyncio.run(discord_bot.recover_missed_mentions(force=True))
            self.assertEqual(discord_bot.BOT_RUNTIME["recovery_runs"], prev_runs)
        finally:
            discord_bot.BOT_RUNTIME["rate_limited_until"] = prev_until

    def test_15_short_direct_greetings_in_kira_channel_and_raw_mention(self):
        """คำทักทาย/ทดสอบสั้นๆ ใน #คุยกับบอต และ raw <@bot_id> ต้องผ่านเกต _is_addressed_to_kira"""
        bot_ch = _make_fake_channel(9910, "🤖﹕𓊈คุยกับบอต𓊉")
        aimee = _make_fake_user(2210, "aimee2325")
        discord_bot._room_observations.pop(9910, None)
        discord_bot._last_human_directed_msg.pop((9910, 2210), None)

        fake_bot = SimpleNamespace(user=_make_fake_user(1569018223154831431, "Kira", is_bot=True))
        with patch.object(discord_bot, "bot", fake_bot):
            for idx, txt in enumerate(("ทดสอบๆ", "สวัสดี", "อยู่ไหม", "ping", "หวัดดี"), start=14100):
                msg = _make_fake_message(idx, txt, aimee, bot_ch)
                self.assertTrue(discord_bot._is_addressed_to_kira(msg), f"Expected accepted in #คุยกับบอต: {txt}")

            # Raw mention fallback even when message.mentions is empty
            general_ch = _make_fake_channel(9911, "general")
            msg_raw = _make_fake_message(14199, "<@1569018223154831431> ทดสอบๆ", aimee, general_ch, mentions=[])
            self.assertTrue(discord_bot._is_addressed_to_kira(msg_raw))

    def test_16_bot_channel_1on1_continuation_and_interruption_reset(self):
        """ในห้องคุยกับบอท: แท็กครั้งเดียวคุยต่อได้เรื่อยๆ พอมีคนอื่นแทรกต้องหยุดจนกว่าจะแท็กใหม่"""
        bot_ch = _make_fake_channel(9920, "🤖﹕𓊈คุยกับบอต𓊉")
        alice = _make_fake_user(3101, "Alice")
        bob = _make_fake_user(3102, "Bob")

        # 1) Alice explicitly tags Kira in bot channel and Kira replies -> session opens
        m1 = _make_fake_message(15001, "ขอเมนูอาหารเย็นหน่อย", alice, bot_ch, mentions=[self.bot_user])
        self.assertTrue(discord_bot._is_addressed_to_kira(m1))
        discord_bot._start_or_refresh_bot_session(bot_ch, alice.id)

        # 2) Alice sends short follow-ups without tagging -> accepted
        self.assertTrue(discord_bot._is_addressed_to_kira(_make_fake_message(15002, "เอาแบบสั้นกว่านี้", alice, bot_ch)))
        self.assertTrue(discord_bot._is_addressed_to_kira(_make_fake_message(15003, "ชอบอันที่ 2", alice, bot_ch)))

        # 3) Bob interrupts mid-conversation without tagging -> rejected AND clears Alice's session
        self.assertFalse(discord_bot._is_addressed_to_kira(_make_fake_message(15004, "แนะนำเกมหน่อย", bob, bot_ch)))
        self.assertNotIn(bot_ch.id, discord_bot._active_bot_sessions)

        # 4) Alice sends follow-up without tagging after Bob interrupted -> MUST stay silent
        self.assertFalse(discord_bot._is_addressed_to_kira(
            _make_fake_message(15005, "กำลังถามเรื่องเมนูอยู่ ช่วยคิดต่อหน่อย", alice, bot_ch)
        ))

        # 5) Alice explicitly tags Kira again -> re-engages and clears interruption
        m_re = _make_fake_message(15006, "เอาใหม่ ขอเมนูผัดผักหน่อย", alice, bot_ch, mentions=[self.bot_user])
        self.assertTrue(discord_bot._is_addressed_to_kira(m_re))
        discord_bot._start_or_refresh_bot_session(bot_ch, alice.id)

        # 6) Follow-up without tagging works again
        self.assertTrue(discord_bot._is_addressed_to_kira(
            _make_fake_message(15007, "ไม่ใส่กระเทียมนะ", alice, bot_ch)
        ))

    def test_17_bot_channel_session_auto_expire_and_general_channel_excluded(self):
        """ต้องหมดเวลาอัตโนมัติ (4 นาที), ปิดเมื่อบอกลา, และห้ามเปิดในห้องทั่วไป (#general)"""
        import time

        bot_ch = _make_fake_channel(9930, "🤖﹕𓊈คุยกับบอต𓊉")
        gen_ch = _make_fake_channel(9931, "ทั่วไป")
        alice = _make_fake_user(3201, "Alice")

        # 1) Auto-expire after ACTIVE_SESSION_TTL_SECONDS
        discord_bot._start_or_refresh_bot_session(bot_ch, alice.id)
        discord_bot._active_bot_sessions[bot_ch.id]["timestamp"] = time.time() - (
            discord_bot.ACTIVE_SESSION_TTL_SECONDS + 10
        )
        self.assertFalse(discord_bot._is_addressed_to_kira(_make_fake_message(15101, "เอาแบบเดิม", alice, bot_ch)))
        self.assertNotIn(bot_ch.id, discord_bot._active_bot_sessions)

        # 2) General channel excluded completely
        discord_bot._start_or_refresh_bot_session(gen_ch, alice.id)
        self.assertNotIn(gen_ch.id, discord_bot._active_bot_sessions)
        self.assertFalse(discord_bot._is_addressed_to_kira(_make_fake_message(15102, "เอาแบบสั้นกว่านี้", alice, gen_ch)))

        # 3) Farewell/disengage clears session cleanly
        discord_bot._start_or_refresh_bot_session(bot_ch, alice.id)
        self.assertFalse(discord_bot._is_addressed_to_kira(_make_fake_message(15103, "ไปนอนละ ฝันดี", alice, bot_ch)))
        self.assertNotIn(bot_ch.id, discord_bot._active_bot_sessions)

    def test_18_custom_emoji_shortcode_and_placeholder_resolution(self):
        """แปลง :emoji_36:, `<:emoji_36:...>`, ผิด ID และ animated emoji เป็นแท็กเต็ม พร้อมเว้น code block และเวลา"""
        fake_guild = SimpleNamespace(emojis=[
            SimpleNamespace(name="emoji_36", id=1578875668916215868, animated=False),
            SimpleNamespace(name="party_cat", id=1580000000000000001, animated=True),
        ])
        self.assertEqual(
            discord_bot.resolve_discord_custom_emojis("สวัสดีค่ะ:emoji_36:", guild=fake_guild),
            "สวัสดีค่ะ <:emoji_36:1578875668916215868>",
        )
        self.assertEqual(
            discord_bot.resolve_discord_custom_emojis("ลองดู `<:emoji_36:...>` นะคะ", guild=fake_guild),
            "ลองดู <:emoji_36:1578875668916215868> นะคะ",
        )
        self.assertEqual(
            discord_bot.resolve_discord_custom_emojis("ผิดไอดี <:emoji_36:111111111111111111>", guild=fake_guild),
            "ผิดไอดี <:emoji_36:1578875668916215868>",
        )
        self.assertEqual(
            discord_bot.resolve_discord_custom_emojis("อนิเมต :party_cat:", guild=fake_guild),
            "อนิเมต <a:party_cat:1580000000000000001>",
        )
        self.assertEqual(
            discord_bot.resolve_discord_custom_emojis("ไม่มีจริง :emoji_999:", guild=fake_guild),
            "ไม่มีจริง",
        )
        code_sample = '```python\nx = ":emoji_36:"\n```\nเวลา 22:16:30 น.'
        self.assertEqual(
            discord_bot.resolve_discord_custom_emojis(code_sample, guild=fake_guild),
            code_sample,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
