# -*- coding: utf-8 -*-
"""
Kira LINE Official Account Router (Phase 1 — 2027 Modular Architecture)
Endpoints: GET /api/line/webhook, GET /api/line/diagnostics, POST /api/line/webhook
"""

import asyncio
import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import JSONResponse

line_oa_router = APIRouter(tags=["line_oa"])


def _get_app():
    import app as _app
    return _app


LINE_DIAGNOSTICS = {
    "total_webhooks_received": 0,
    "total_messages_processed": 0,
    "last_event_time": None,
    "last_user_id": None,
    "last_user_text": None,
    "last_signature_valid": None,
    "last_reply_status": None,
    "last_reply_error": None,
    "last_reply_time": None,
    "recent_logs": [],
}


def _record_line_diagnostic(action: str, **kwargs):
    tz = timezone(timedelta(hours=7))
    now_str = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")
    entry = {"time": now_str, "action": action, **kwargs}
    LINE_DIAGNOSTICS["recent_logs"].insert(0, entry)
    if len(LINE_DIAGNOSTICS["recent_logs"]) > 30:
        LINE_DIAGNOSTICS["recent_logs"] = LINE_DIAGNOSTICS["recent_logs"][:30]

    if action == "webhook_received":
        LINE_DIAGNOSTICS["total_webhooks_received"] += 1
        LINE_DIAGNOSTICS["last_event_time"] = now_str
        LINE_DIAGNOSTICS["last_signature_valid"] = kwargs.get("signature_valid")
    elif action == "message_processed":
        LINE_DIAGNOSTICS["total_messages_processed"] += 1
        LINE_DIAGNOSTICS["last_user_text"] = kwargs.get("user_text")
        LINE_DIAGNOSTICS["last_user_id"] = kwargs.get("user_id")
    elif action in ("reply_sent", "reply_skipped", "reply_exception"):
        LINE_DIAGNOSTICS["last_reply_status"] = kwargs.get("status_code", "error")
        LINE_DIAGNOSTICS["last_reply_error"] = kwargs.get("error")
        LINE_DIAGNOSTICS["last_reply_time"] = now_str


def verify_line_signature(body_bytes: bytes, signature: str) -> bool:
    """ตรวจสอบ HMAC-SHA256 Signature ที่ส่งมาจาก LINE Platform"""
    _app = _get_app()
    secret = (_app.LINE_CHANNEL_SECRET or "").strip()
    if not secret:
        return True
    if not signature:
        return False
    try:
        computed_signature = base64.b64encode(
            hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).digest()
        ).decode("utf-8")
        is_valid = hmac.compare_digest(computed_signature, signature.strip())
        if not is_valid:
            print(f"⚠️ [LINE OA] Signature Mismatch! Given: {signature[:10]}... Computed: {computed_signature[:10]}...")
        return is_valid
    except Exception as e:
        print(f"❌ [LINE OA] Signature Verification Error: {e}")
        return False


async def send_line_reply(reply_token: str, messages: list) -> bool:
    """ส่งข้อความตอบกลับไปยัง LINE Messaging API (Reply Message)"""
    _app = _get_app()
    token = (_app.LINE_CHANNEL_ACCESS_TOKEN or "").strip()
    if not token:
        err_msg = "LINE_CHANNEL_ACCESS_TOKEN is not set on server"
        print(f"ℹ️ [LINE OA] Standby: {err_msg}, skipping outbound call.")
        _record_line_diagnostic("reply_skipped", error=err_msg)
        return False
    if not reply_token:
        _record_line_diagnostic("reply_skipped", error="reply_token empty")
        return False

    url = "https://api.line.me/v2/bot/message/reply"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}

    formatted_messages = []
    for m in messages[:5]:
        if isinstance(m, str):
            clean_m = _app.sanitize_ai_reply_for_chat(m)
            if clean_m:
                formatted_messages.append({"type": "text", "text": clean_m[:4900]})
        elif isinstance(m, dict):
            if m.get("type") == "text" and "text" in m:
                m_copy = dict(m)
                m_copy["text"] = _app.sanitize_ai_reply_for_chat(m_copy["text"])[:4900]
                formatted_messages.append(m_copy)
            else:
                formatted_messages.append(m)

    payload = {"replyToken": reply_token, "messages": formatted_messages}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            success = resp.status_code == 200
            err_text = "" if success else resp.text[:200]
            _record_line_diagnostic(
                "reply_sent",
                status_code=resp.status_code,
                success=success,
                error=err_text,
                reply_token=reply_token[:10] if reply_token else "",
            )
            if success:
                print(f"✅ [LINE OA Reply Success] HTTP 200 OK sent to replyToken: {reply_token[:10]}...")
                return True
            print(f"❌ [LINE OA Reply Failed] Status: {resp.status_code}, Body: {resp.text}")
            return False
    except Exception as e:
        print(f"❌ [LINE OA Reply Exception]: {e}")
        _record_line_diagnostic("reply_exception", error=str(e), reply_token=reply_token[:10] if reply_token else "")
        return False


async def process_line_chat_event(user_text: str, reply_token: str, user_id: str):
    """ประมวลผลข้อความจากผู้ใช้งาน LINE: Smart Keyword Triggers + High-Speed Multi-Brain AI Engine"""
    _app = _get_app()
    clean_text = user_text.strip()
    lower_text = clean_text.lower()
    line_username = f"line_{user_id}"

    try:
        _app.log_chat(username=line_username, role="User", content=clean_text, session_id=line_username)
    except Exception as e:
        print(f"⚠️ [LINE OA Log Error]: {e}")

    payment_keywords = ["โปร", "สมัคร", "โอนเงิน", "ราคา", "บัญชี", "แพ็กเกจ", "vip", "pro", "founder", "subscription", "ชำระเงิน", "เลขบัญชี"]
    if any(k in lower_text for k in payment_keywords):
        reply_msg = (
            "ข้อมูลแพ็กเกจสมาชิก Kira AI Official ค่ะ\n\n"
            "รายละเอียดและอัตราค่าบริการแพ็กเกจ:\n\n"
            "1. Free Trial (ฟรี 0 บาท / 30 วัน • 1 เดือนเต็ม):\n"
            "• โควตา 100 ข้อความต่อวัน ฟรีตลอด 30 วัน (จำกัด 1 บัญชี / 1 ครั้ง)\n"
            "• เข้าถึงสภา 4 ผู้บริหาร (Virtual Boardroom) วันละ 3 ครั้ง\n"
            "• Live Canvas พรีวิวโค้ดและผังงาน\n"
            "• กดรับสิทธิ์บนหน้าเว็บเปิดใช้ทันที ไม่ต้องโอนเงินหรือแนบสลิป\n\n"
            "2. Kira Pro (129 บาท / 30 วัน • แพ็กเกจแนะนำ):\n"
            "• โควตา 500 ข้อความต่อวัน นาน 30 วันเต็ม (เฉลี่ยวันละ ~4.30 บาท)\n"
            "• ประชุมสภา 4 ผู้บริหาร (Virtual Boardroom) ไม่จำกัดครั้ง\n"
            "• Live Canvas และคลังความจำ Knowledge Graph Memory\n"
            "• ชำระรายเดือน ไม่มีข้อผูกมัด\n\n"
            "3. Founder Pass (499 บาท / 365 วัน):\n"
            "• สิทธิ์ระดับ Pro ตลอด 365 วัน (เฉลี่ย ~41.5 บาทต่อเดือน)\n"
            "• ประหยัดกว่าการต่ออายุรายเดือน 68%\n"
            "• โควตา 1,000 ข้อความต่อวัน ตลอดระยะเวลาสมาชิก\n"
            "• ตราประจำตัว Founder Edition บนโปรไฟล์\n\n"
            "ช่องทางชำระเงินและเปิดใช้งานสิทธิ์:\n"
            "สามารถเลือกแพ็กเกจและชำระผ่านระบบ PromptPay QR อย่างปลอดภัยได้ที่:\n"
            "https://kira-public-engine.onrender.com/\n\n"
            "ระบบตรวจสอบและเปิดใช้งานสิทธิ์ให้โดยอัตโนมัติตลอด 24 ชั่วโมงค่ะ"
        )
        try:
            _app.log_chat(username=line_username, role="Kira", content=reply_msg, session_id=line_username)
        except Exception:
            pass
        await _app.send_line_reply(reply_token, [reply_msg])
        return

    web_keywords = ["เว็บ", "เว็บไซ", "boardroom", "canvas", "mind map", "link", "ลิงก์", "ทางเข้า", "หน้าเว็บ"]
    if any(k in lower_text for k in web_keywords):
        reply_msg = (
            "สามารถเข้าใช้งานระบบเว็บเต็มรูปแบบของคิระได้ที่:\n"
            "https://kira-public-engine.onrender.com/\n\n"
            "เครื่องมือหลักบนหน้าเว็บ:\n"
            "• Virtual Boardroom: วิเคราะห์มุมมองร่วมกัน 4 ผู้บริหาร (CEO, CFO, CPO, CTO)\n"
            "• Split Canvas: พื้นที่เขียนโค้ดและพรีวิวงานแบบเรียลไทม์\n"
            "• Living Mind Map: แผนผังความคิดเชื่อมโยงโครงสร้างอัตโนมัติ\n"
            "• Study Co-Pilot & สแกนสลิป/ลบพื้นหลัง: ครบจบในที่เดียว\n\n"
            "หรือสามารถสนทนากับคิระผ่าน LINE นี้ได้ตลอด 24 ชั่วโมงค่ะ"
        )
        try:
            _app.log_chat(username=line_username, role="Kira", content=reply_msg, session_id=line_username)
        except Exception:
            pass
        await _app.send_line_reply(reply_token, [reply_msg])
        return

    help_keywords = ["?", "ช่วย", "คำสั่ง", "ทำอะไรได้บ้าง", "help", "menu", "เมนู"]
    if clean_text in help_keywords or lower_text in help_keywords:
        reply_msg = (
            "🤖 ยินดีที่ได้ดูแลค่ะ! หนูชื่อ \"คิระ\" เป็น AI ผู้ช่วยส่วนตัวและวิศวกรระบบของคุณค่ะ\n\n"
            "💡 สิ่งที่คิระช่วยได้ทันทีใน LINE:\n"
            "• ถาม-ตอบ ให้คำปรึกษาธุรกิจ วางกลยุทธ์การตลาด และวิเคราะห์ข้อมูล\n"
            "• ช่วยเขียนโค้ด แปลงภาษา แก้บั๊ก และแนะนำสถาปัตยกรรมระบบ\n"
            "• สรุปบทความ วางแผนการเรียน และให้คำปรึกษาทั่วไป\n"
            "• ดูแพ็กเกจสมาชิก พิมพ์ \"แพ็กเกจ\" หรือ \"โปรโมชั่น\"\n"
            "• ทางเข้าระบบเว็บ พิมพ์ \"หน้าเว็บ\"\n\n"
            "พิมพ์คุยกับหนูเหมือนเพื่อนร่วมงานได้เลยนะคะ หนูพร้อมดูแลเต็มที่ค่ะ! ✨"
        )
        try:
            _app.log_chat(username=line_username, role="Kira", content=reply_msg, session_id=line_username)
        except Exception:
            pass
        await _app.send_line_reply(reply_token, [reply_msg])
        return

    try:
        lk_line_ctx = ""
        try:
            lk_line_ctx, _ = _app.build_living_knowledge_context(
                query=clean_text,
                username=line_username,
                include_telemetry=True,
                top_k=2,
            )
        except Exception:
            pass

        system_directive = (
            "คุณคือ Kira (คิระ) วิศวกร AI หญิงสุดน่ารัก อ่อนหวาน ฉลาด รอบรู้ ช่วยเหลือผู้ใช้งานอย่างจริงใจและมืออาชีพ "
            "แทนตัวเองว่า 'หนู' หรือ 'คิระ' และลงท้ายด้วย 'ค่ะ/นะคะ' เสมอ "
            "ตอบคำถามให้กระชับ ชัดเจน มีสาระ อ่านง่าย เหมาะกับหน้าจอแชต LINE "
            "ข้อห้ามสำคัญสูงสุด: ห้ามแสดงกระบวนการคิด (Chain of Thought), ห้ามใส่แท็ก <think> หรือ [THINKING], ห้ามอ้างอิงถึงคำสั่งของผู้พัฒนา (Developer Instruction) เด็ดขาด ให้ตอบเฉพาะเนื้อหาคำตอบสุดท้ายที่สุภาพ น่ารัก และเป็นประโยชน์ต่อผู้ใช้ทันที "
            "ข้อมูลแพ็กเกจสมาชิกอย่างเป็นทางการของ Kira AI (ห้ามตอบนอกเหนือจากนี้เด็ดขาด):\n"
            "- Free Trial: ฟรี 0 บาท ใช้งานได้ 30 วัน (1 เดือนเต็ม, โควตา 100 ข้อความ/วัน, กดรับสิทธิ์บนหน้าเว็บได้ 1 บัญชี / 1 ครั้ง)\n"
            "- Kira Pro: 129 บาท ใช้งานได้ 30 วัน (โควตา 500 ข้อความ/วัน)\n"
            "- Founder Pass: 499 บาท ใช้งานได้ 365 วัน (1 ปีเต็ม, โควตา 1,000 ข้อความ/วัน)\n"
            "ทุกแพ็กเกจมีระยะเวลากำหนดชัดเจนตามที่ระบุ การสมัครชำระเงินทุกครั้งต้องทำผ่านหน้าเว็บ https://kira-public-engine.onrender.com/ เท่านั้น ห้ามเปิดเผยข้อมูลส่วนบุคคลหรือเลขบัญชีธนาคารส่วนตัวเด็ดขาด และห้ามใช้ข้อความเชิงเทคนิคหลังบ้าน เช่น 'ตรงตามระบบจริง 100%'\n"
            + _app.CREATOR_IDENTITY_RULE_TH
            + lk_line_ctx
        )

        history = [_app.SystemMessage(content=system_directive)]
        try:
            prev_rows = _app.execute_query(
                "SELECT role, content FROM logs WHERE username = ? ORDER BY id DESC LIMIT 4",
                (line_username,),
                fetch="all",
            )
            if prev_rows:
                for role, content in reversed(prev_rows[:-1]):
                    if role == "User":
                        history.append(_app.HumanMessage(content=content))
                    elif role == "Kira":
                        clean_prev = _app.sanitize_ai_reply_for_chat(content)
                        if clean_prev:
                            history.append(_app.AIMessage(content=clean_prev))
        except Exception as e_hist:
            print(f"⚠️ [LINE OA History Query Error]: {e_hist}")

        history.append(_app.HumanMessage(content=clean_text))
        fast_preferred_model = _app.PREFERRED_FLASH or _app.PREFERRED_PRO
        try:
            success, chunks, _ = await asyncio.wait_for(
                _app._try_all_keys_and_models(history, preferred_model=fast_preferred_model, ui_lang="th"),
                timeout=7.0,
            )
        except asyncio.TimeoutError:
            print("⏱️ [LINE OA] AI Latency exceeded 7.0s. Activating instant emergency response.")
            emergency_chunks = _app._synthesize_autonomous_emergency_response(history, "LINE Reply Token Expiry Guard", ui_lang="th")
            success, chunks = True, emergency_chunks

        if success and chunks:
            ai_reply = _app.sanitize_ai_reply_for_chat("".join(chunks), user_query=clean_text)
        else:
            ai_reply = ""

        if not ai_reply or not ai_reply.strip():
            q_lower = clean_text.strip().lower()
            is_greeting = any(q_lower.startswith(g) or q_lower == g for g in ["สวัสดี", "หวัดดี", "ดีครับ", "ดีค่ะ", "hello", "hi", "hey"])
            if is_greeting:
                ai_reply = "สวัสดีค่ะ! หนูชื่อ \"คิระ\" ยินดีที่ได้คุยกับคุณนะคะ 💜✨ มีเรื่องไหนให้หนูช่วยวิเคราะห์ วางแผน หรือแนะนำ แจ้งหนูได้เลยนะคะ หนูพร้อมดูแลเต็มที่ค่ะ! 🥰"
            else:
                ai_reply = (
                    "สำหรับประเด็นนี้ คิระขอแนะนำแนวทางที่เหมาะสมและมีประสิทธิภาพที่สุดให้ดังนี้ค่ะ 💡✨\n\n"
                    "1. วิเคราะห์และกำหนดแกนหลักของงานให้ชัดเจนเพื่อผลลัพธ์ที่รวดเร็ว\n"
                    "2. ปฏิบัติตามมาตรฐานสากล (Best Practices) เพื่อความถูกต้องแม่นยำ\n\n"
                    "หากต้องการรายละเอียดเชิงลึกในจุดใด พิมพ์สอบถามคิระต่อได้ตลอดเวลาเลยนะคะ 💜"
                )

        try:
            _app.log_chat(username=line_username, role="Kira", content=ai_reply, session_id=line_username)
        except Exception:
            pass
        await _app.send_line_reply(reply_token, [ai_reply])
    except Exception as e_ai:
        print(f"❌ [LINE OA AI Generation Error]: {e_ai}")
        fallback_msg = "ขออภัยนะคะ คิระกำลังรีเฟรชระบบการสื่อสารสักครู่ คุณสามารถพิมพ์คำถามใหม่อีกครั้ง หรือเข้าสู่ระบบหน้าเว็บได้ที่ https://kira-public-engine.onrender.com/ นะคะ 💜"
        await _app.send_line_reply(reply_token, [fallback_msg])


@line_oa_router.get("/api/line/webhook")
async def line_webhook_health():
    """Endpoint สำหรับตรวจสอบสถานะของ LINE Messaging API Webhook Engine"""
    _app = _get_app()
    tz = timezone(timedelta(hours=7))
    token_set = bool(_app.LINE_CHANNEL_ACCESS_TOKEN and len(_app.LINE_CHANNEL_ACCESS_TOKEN.strip()) > 10)
    secret_set = bool(_app.LINE_CHANNEL_SECRET and len(_app.LINE_CHANNEL_SECRET.strip()) > 5)
    return {
        "status": "online",
        "service": "Kira LINE Official Account Webhook Engine",
        "version": _app.KIRA_SYSTEM_VERSION,
        "channel_configured": bool(token_set and secret_set),
        "channel_secret_set": secret_set,
        "channel_access_token_set": token_set,
        "total_webhooks_received": LINE_DIAGNOSTICS["total_webhooks_received"],
        "total_messages_processed": LINE_DIAGNOSTICS["total_messages_processed"],
        "last_event_time": LINE_DIAGNOSTICS["last_event_time"],
        "endpoint": "/api/line/webhook",
        "timestamp": datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S"),
    }


@line_oa_router.get("/api/line/diagnostics")
async def line_diagnostics_endpoint():
    """Live diagnostic telemetry data for LINE Messaging API Webhook & Outbound Deliveries"""
    _app = _get_app()
    tz = timezone(timedelta(hours=7))
    token_set = bool(_app.LINE_CHANNEL_ACCESS_TOKEN and len(_app.LINE_CHANNEL_ACCESS_TOKEN.strip()) > 10)
    secret_set = bool(_app.LINE_CHANNEL_SECRET and len(_app.LINE_CHANNEL_SECRET.strip()) > 5)
    return {
        "status": "online",
        "service": "Kira LINE OA Diagnostics Hub",
        "version": _app.KIRA_SYSTEM_VERSION,
        "timestamp": datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S"),
        "channel_access_token_configured": token_set,
        "channel_secret_configured": secret_set,
        "channel_access_token_preview": (_app.LINE_CHANNEL_ACCESS_TOKEN[:10] + "...") if token_set else None,
        "channel_secret_preview": (_app.LINE_CHANNEL_SECRET[:6] + "...") if secret_set else None,
        "diagnostics": LINE_DIAGNOSTICS,
    }


@line_oa_router.post("/api/line/webhook")
async def line_webhook(request: Request, background_tasks: BackgroundTasks):
    """LINE Messaging API Webhook Endpoint (รับข้อความและ Event จากผู้ใช้ LINE)"""
    signature = request.headers.get("x-line-signature", "")
    body_bytes = await request.body()
    sig_valid = verify_line_signature(body_bytes, signature)
    _record_line_diagnostic("webhook_received", signature_valid=sig_valid, sig_len=len(signature), body_len=len(body_bytes))

    if not sig_valid:
        print(f"❌ [LINE OA Webhook] Invalid signature from client! Sig: {signature[:12]}...")
        return JSONResponse(status_code=400, content={"status": "error", "message": "Invalid LINE signature"})

    try:
        data = json.loads(body_bytes.decode("utf-8", errors="ignore"))
    except Exception as e:
        _record_line_diagnostic("json_error", error=str(e))
        return JSONResponse(status_code=400, content={"status": "error", "message": f"Invalid JSON: {e}"})

    events = data.get("events", [])
    if not events:
        print("✅ [LINE OA Webhook] LINE Console Verification Ping (events=[]) accepted successfully.")
        return {"status": "ok", "message": "Webhook verified successfully"}

    for event in events:
        event_type = event.get("type")
        reply_token = event.get("replyToken")
        source = event.get("source", {})
        user_id = source.get("userId", "anonymous")

        if event_type == "message":
            msg = event.get("message", {})
            msg_type = msg.get("type", "text")
            if msg_type == "text":
                user_text = msg.get("text", "")
                _record_line_diagnostic("message_processed", user_text=user_text[:80], user_id=user_id, has_token=bool(reply_token))
                if reply_token:
                    background_tasks.add_task(process_line_chat_event, user_text, reply_token, user_id)
            elif msg_type == "sticker":
                _record_line_diagnostic("sticker_received", user_id=user_id, has_token=bool(reply_token))
                if reply_token:
                    background_tasks.add_task(send_line_reply, reply_token, ["ขอบคุณสำหรับสติกเกอร์น่ารักๆ นะคะ! 🥰 คิระพร้อมช่วยเหลือคุณเสมอค่ะ มีคำถาม ปรึกษาธุรกิจ ช่วยเขียนโค้ด หรืออยากให้หนูช่วยงานอะไร พิมพ์บอกหนูได้เลยนะคะ 💜✨"])
            elif msg_type == "image":
                _record_line_diagnostic("image_received", user_id=user_id, has_token=bool(reply_token))
                if reply_token:
                    background_tasks.add_task(send_line_reply, reply_token, [
                        "ได้รับรูปภาพเรียบร้อยแล้วค่ะ! 📸\n\n"
                        "ตอนนี้ระบบวิเคราะห์ภาพ ตรวจโค้ด และอ่านเอกสารจากหน้าจอ เปิดให้บริการเต็มรูปแบบผ่านหน้าเว็บ Split Canvas นะคะ\n"
                        "👉 https://kira-public-engine.onrender.com/\n\n"
                        "หรือคุณสามารถพิมพ์คำถามหรือโจทย์ที่ต้องการให้คิระช่วยวิเคราะห์ในแชตนี้ได้เลยนะคะ หนูพร้อมดูแลเต็มที่ค่ะ! 💜"
                    ])
            else:
                _record_line_diagnostic("media_received", media_type=msg_type, user_id=user_id, has_token=bool(reply_token))
                if reply_token:
                    background_tasks.add_task(send_line_reply, reply_token, [
                        "ได้รับข้อมูลเรียบร้อยแล้วค่ะ! ✨\n\n"
                        "เพื่อความสะดวกรวดเร็วและแม่นยำสูงสุด คุณสามารถพิมพ์ข้อความสิ่งที่ต้องการปรึกษา สอบถาม หรือให้คิระช่วยคิดงานในแชตนี้ได้ตลอด 24 ชั่วโมงเลยนะคะ หนูพร้อมดูแลเต็มที่ค่ะ 🥰"
                    ])
        elif event_type == "follow":
            _record_line_diagnostic("follow_event", user_id=user_id, has_token=bool(reply_token))
            if reply_token:
                background_tasks.add_task(send_line_reply, reply_token, [
                    "สวัสดีค่ะ! หนูชื่อ \"คิระ\" (Kira AI) ยินดีที่ได้รู้จักนะคะ 💜✨\n\n"
                    "หนูเป็น AI ผู้ช่วยส่วนตัวและวิศวกรระบบของคุณ พร้อมช่วยงานทั้ง:\n"
                    "• ตอบคำถามและให้คำปรึกษาธุรกิจ\n"
                    "• ช่วยเขียนโค้ด แปลงภาษา วิเคราะห์ระบบ\n"
                    "• วางแผนการตลาดและสรุปเนื้อหา\n\n"
                    "💡 เริ่มต้นคุยกับหนู พิมพ์คำถามที่อยากรู้ หรือพิมพ์ '?' เพื่อดูเมนูแนะนำได้เลยนะคะ หนูพร้อมดูแลเต็มที่ค่ะ! 🥰"
                ])
        elif event_type == "postback":
            postback_data = event.get("postback", {}).get("data", "")
            _record_line_diagnostic("postback_received", postback_data=postback_data, user_id=user_id, has_token=bool(reply_token))
            if reply_token:
                background_tasks.add_task(process_line_chat_event, postback_data, reply_token, user_id)
        elif event_type == "unfollow":
            _record_line_diagnostic("unfollow_event", user_id=user_id)

    return {"status": "ok", "processed_events": len(events)}
