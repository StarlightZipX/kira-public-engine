# -*- coding: utf-8 -*-
"""
Kira Subscription & Monetization Router (Phase 1 — 2027 Modular Architecture)
Preserves Boss's real KBANK / PromptPay account untouched.
"""

import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

billing_router = APIRouter(tags=["billing"])


def _get_app():
    import app as _app
    return _app


class SubscriptionOrderCreateRequest(BaseModel):
    username: str
    plan_type: Optional[str] = None
    plan_id: Optional[str] = None
    payment_rail: Optional[str] = "promptpay"
    currency: Optional[str] = "THB"


class SubscriptionSlipUploadRequest(BaseModel):
    order_id: str
    slip_image: Optional[str] = None
    slip_image_base64: Optional[str] = None
    username: Optional[str] = None


class SubscriptionApproveRequest(BaseModel):
    order_id: str
    admin_username: Optional[str] = "boss"


class SubscriptionRejectRequest(BaseModel):
    order_id: str
    reason: Optional[str] = "สลิปไม่ถูกต้องหรือไม่พบยอดโอน"
    admin_username: Optional[str] = "boss"


def parse_slip_ai_json(raw_text: str) -> dict:
    """Parse JSON from AI output even if wrapped in markdown code blocks"""
    clean = raw_text.strip()
    if "```json" in clean:
        clean = clean.split("```json")[1].split("```")[0].strip()
    elif "```" in clean:
        clean = clean.split("```")[1].split("```")[0].strip()

    match = re.search(r"\{.*\}", clean, re.DOTALL)
    if match:
        clean = match.group(0)

    try:
        return json.loads(clean)
    except Exception as e:
        return {"error": f"JSON parse error: {e}", "raw": raw_text}


def verify_slip_data(data: dict, expected_amount: float) -> tuple:
    """Verify extracted slip details against Boss real account directives: (is_valid, reason, confidence)"""
    if not isinstance(data, dict) or data.get("error"):
        return False, "ไม่สามารถวิเคราะห์ข้อมูลบนสลิปได้ชัดเจน", 0.0

    if not data.get("is_bank_slip", False):
        return False, "ภาพที่แนบไม่ใช่สลิปการโอนเงินของธนาคารที่ถูกต้อง", 0.0

    receiver_name = str(data.get("receiver_name", "")).lower()
    receiver_acc = str(data.get("receiver_account", "")).replace("-", "").replace(" ", "")

    boss_name_match = any(k in receiver_name for k in ["ศิวัช", "รอสวัสดิ์", "siwat", "rosawat", "rotsawat"])
    boss_acc_match = any(k in receiver_acc for k in ["0049992525", "992525", "004999252517585", "2525", "252-5"])

    if not (boss_name_match or boss_acc_match):
        detected_rec = data.get("receiver_name") or data.get("receiver_account") or "ไม่ระบุ"
        return False, f"ชื่อบัญชีปลายทางไม่ถูกต้อง (ตรวจพบ: {detected_rec}) ต้องโอนเข้าบัญชีคุณศิวัช รอสวัสดิ์ เท่านั้นค่ะ", 0.2

    try:
        amt = float(data.get("amount", 0.0))
    except (ValueError, TypeError):
        amt = 0.0

    if amt < (expected_amount - 1.0):
        return False, f"ยอดเงินในสลิป (฿{amt:.2f}) ไม่ตรงกับราคาแพ็กเกจ (฿{expected_amount:.2f})", 0.4

    confidence = float(data.get("confidence", 0.95))
    return True, "สลิปถูกต้อง ยอดเงินและบัญชีปลายทางตรงกับบัญชีของบอส", confidence


async def _verify_slip_with_ai(slip_base64: str, expected_amount: float, order_id: str) -> dict:
    """Kira Vision AI Automated Slip Audit & Anti-Fraud Shield"""
    _app = _get_app()
    if not slip_base64 or len(slip_base64) < 100:
        return {
            "status": "rejected",
            "is_valid": False,
            "reason": "ข้อมูลรูปภาพสลิปไม่สมบูรณ์หรือไม่ถูกต้อง",
            "confidence": 0.0,
            "details": {},
        }

    img_url = slip_base64 if slip_base64.startswith("data:image/") else f"data:image/jpeg;base64,{slip_base64}"
    vision_prompt = (
        "คุณคือผู้ตรวจสอบสลิปโอนเงินธนาคารของไทย (Thai Bank Slip Auditor AI) ระดับ Enterprise\n"
        "กรุณาวิเคราะห์ภาพนี้อย่างละเอียด และตอบกลับเป็น JSON เท่านั้น (ไม่มี Markdown หรือคำอธิบายอื่น) โดยมีโครงสร้างดังนี้:\n"
        "{\n"
        '  "is_bank_slip": true หรือ false,\n'
        '  "bank_name": "ชื่อธนาคารต้นทางหรือปลายทาง เช่น KBANK, SCB, KTB, BBL, TTB, GSB, TrueMoney หรือ PromptPay",\n'
        '  "sender_name": "ชื่อผู้โอน",\n'
        '  "receiver_name": "ชื่อผู้รับโอนเงิน",\n'
        '  "receiver_account": "เลขที่บัญชีหรือพร้อมเพย์ผู้รับ",\n'
        '  "amount": 199.0,\n'
        '  "transaction_ref": "รหัสอ้างอิงการทำรายการ หรือ Transaction ID บนสลิป",\n'
        '  "datetime": "วันและเวลาที่โอน",\n'
        '  "confidence": 0.95,\n'
        '  "notes": "หมายเหตุสั้นๆ"\n'
        "}\n"
        "ข้อกำหนดสำคัญ: หากภาพไม่ใช่สลิปการโอนเงิน (เช่น รูปคน รูปวิว มีม หรือภาพว่างเปล่า) ให้ใส่ is_bank_slip: false"
    )
    messages = [
        _app.HumanMessage(content=[
            {"type": "text", "text": vision_prompt},
            {"type": "image_url", "image_url": {"url": img_url}},
        ])
    ]

    try:
        preferred_model = "nvidia/nemotron-3.5-super-vl:free" if _app.OPENROUTER_API_KEYS else _app.PREFERRED_PRO
        s, chunks, err = await _app._try_all_keys_and_models(messages, preferred_model, ui_lang="th")
        if s and chunks:
            raw_reply = "".join(chunks)
            parsed_data = parse_slip_ai_json(raw_reply)
            trans_ref = str(parsed_data.get("transaction_ref") or "").strip()
            if trans_ref and len(trans_ref) >= 6:
                dup = _app.execute_query(
                    "SELECT id, order_id, username, created_at FROM subscription_orders WHERE trans_ref=? AND status='approved' AND order_id!=?",
                    (trans_ref, order_id),
                    fetch="one",
                )
                if dup:
                    return {
                        "status": "rejected",
                        "is_valid": False,
                        "reason": f"สลิปนี้ (เลขที่อ้างอิง {trans_ref}) เคยถูกนำมาใช้และอนุมัติไปแล้วในคำสั่งซื้อ {dup[1]}",
                        "fraud_type": "DUPLICATE_SLIP",
                        "confidence": 0.99,
                        "details": parsed_data,
                    }
            is_valid, reason, conf = _app.verify_slip_data(parsed_data, expected_amount)
            return {
                "status": "approved" if is_valid else "rejected",
                "is_valid": is_valid,
                "reason": reason,
                "confidence": conf,
                "trans_ref": trans_ref,
                "details": parsed_data,
            }
        return {
            "status": "pending_review",
            "is_valid": False,
            "reason": "ระบบตรวจสอบอัตโนมัติมีปริมาณคำขอสูง บันทึกสลิปและส่งต่อให้ผู้ดูแลระบบตรวจสอบเพิ่มเติมแล้ว",
            "confidence": 0.5,
            "trans_ref": "",
            "details": {"error": err or "Vision timeout"},
        }
    except Exception as e:
        return {
            "status": "pending_review",
            "is_valid": False,
            "reason": f"เกิดข้อผิดพลาดในการวิเคราะห์ด้วย AI: {str(e)}",
            "confidence": 0.0,
            "trans_ref": "",
            "details": {"error": str(e)},
        }


@billing_router.get("/api/subscription/plans")
async def get_subscription_plans():
    """ดึงรายการแพ็กเกจและข้อมูลการชำระเงินจริงของบอส (PromptPay + International Rail)"""
    _app = _get_app()
    plans = [
        _app.SUBSCRIPTION_PLANS["trial"],
        _app.SUBSCRIPTION_PLANS["pro"],
        _app.SUBSCRIPTION_PLANS["founder"],
    ]
    return {
        "status": "success",
        "plans": plans,
        "promptpay_number": _app.PROMPTPAY_NUMBER,
        "promptpay_name": _app.PROMPTPAY_NAME,
        "promptpay_bank": _app.PROMPTPAY_BANK,
        "promptpay_account": _app.PROMPTPAY_ACCOUNT_MASKED,
        "promptpay_account_masked": _app.PROMPTPAY_ACCOUNT_MASKED,
        "promptpay_qr_url": _app.PROMPTPAY_QR_IMAGE,
        "promptpay": {
            "number": _app.PROMPTPAY_NUMBER,
            "name": _app.PROMPTPAY_NAME,
            "bank": _app.PROMPTPAY_BANK,
            "account": _app.PROMPTPAY_ACCOUNT_MASKED,
            "qr_url": _app.PROMPTPAY_QR_IMAGE,
        },
        "international": _app.INTERNATIONAL_BANK_DETAILS,
    }


@billing_router.get("/api/subscription/status/{username}")
async def get_subscription_status(username: str):
    """ตรวจสอบสถานะสมาชิกปัจจุบันของผู้ใช้ พร้อมประวัติคำสั่งซื้อล่าสุด"""
    _app = _get_app()
    status = _app.get_user_plan_status(username)
    clean_user = (username or "").strip()

    recent_order = _app.execute_query(
        "SELECT order_id, plan_type, plan_title, amount, status, created_at, rejection_reason FROM subscription_orders WHERE username=? ORDER BY id DESC LIMIT 1",
        (clean_user,),
        fetch="one",
    )
    order_data = None
    if recent_order:
        order_data = {
            "order_id": recent_order[0],
            "plan_type": recent_order[1],
            "plan_title": recent_order[2],
            "amount": recent_order[3],
            "status": recent_order[4],
            "created_at": recent_order[5],
            "rejection_reason": recent_order[6],
        }
    return {"status": "success", "subscription": status, "recent_order": order_data}


def _claim_free_trial_for_user(username: str) -> dict:
    """เปิดสิทธิ์ทดลองใช้ฟรี 1 เดือน (30 วัน • ฿0) ทันทีโดยไม่ต้องโอนสลิป (จำกัด 1 บัญชี / 1 ครั้ง)"""
    _app = _get_app()
    clean_user = (username or "").strip()
    if not clean_user or clean_user.lower() == "guest" or clean_user.lower().startswith("guest_"):
        raise HTTPException(
            status_code=401,
            detail="กรุณาสมัครสมาชิกหรือเข้าสู่ระบบก่อนรับสิทธิ์ทดลองใช้ฟรี 1 เดือนค่ะ",
        )

    user_row = _app.execute_query(
        "SELECT id, plan, plan_expire_date, subscription_status FROM users WHERE username=?",
        (clean_user,),
        fetch="one",
    )
    if not user_row:
        raise HTTPException(
            status_code=401,
            detail="กรุณาสมัครสมาชิกหรือเข้าสู่ระบบก่อนรับสิทธิ์ทดลองใช้ฟรี 1 เดือนค่ะ",
        )

    if _app.has_user_claimed_free_trial(clean_user):
        raise HTTPException(
            status_code=409,
            detail="บัญชีนี้เคยรับสิทธิ์ทดลองใช้ฟรี 1 เดือนไปแล้วค่ะ (จำกัด 1 บัญชี / 1 ครั้ง)",
        )

    cur_status = _app.get_user_plan_status(clean_user)
    if cur_status.get("is_active") and cur_status.get("plan") in ("pro", "founder"):
        raise HTTPException(
            status_code=400,
            detail="บัญชีของคุณมีแพ็กเกจระดับสูงเปิดใช้งานอยู่แล้วค่ะ",
        )

    tz = timezone(timedelta(hours=7))
    now = datetime.now(tz)
    expire_dt = now + timedelta(days=30)
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    expire_str = expire_dt.strftime("%Y-%m-%d %H:%M:%S")
    expire_display = expire_dt.strftime("%d/%m/%Y")
    order_id = f"TRIAL-KIRA-{secrets.token_hex(4).upper()}"

    try:
        _app.execute_query(
            "UPDATE users SET plan='trial', plan_expire_date=?, subscription_status='active', trial_claimed=1 WHERE username=?",
            (expire_str, clean_user),
        )
    except Exception:
        _app.execute_query(
            "UPDATE users SET plan='trial', plan_expire_date=?, subscription_status='active' WHERE username=?",
            (expire_str, clean_user),
        )

    _app.execute_query(
        """
        INSERT INTO subscription_orders (order_id, username, plan_type, plan_title, amount, duration_days, status, created_at, reviewed_at, ai_verified, ai_confidence, trans_ref)
        VALUES (?, ?, 'trial', 'Free Trial (1 เดือน)', 0, 30, 'approved', ?, ?, 1, 1.0, 'FREE_TRIAL_30D')
        """,
        (order_id, clean_user, now_str, now_str),
    )

    plan_info = _app.SUBSCRIPTION_PLANS["trial"]
    welcome_msg = (
        f"เปิดสิทธิ์ทดลองใช้ฟรี 1 เดือน (**Free Trial**) สำเร็จเรียบร้อยแล้วค่ะ 🎉\n"
        f"• โควตา 100 ข้อความ/วัน + Virtual Boardroom วันละ 3 ครั้ง\n"
        f"• ใช้งานได้ถึงวันที่ {expire_display} (ครบกำหนดจะกลับเป็นแพ็กเกจ Free อัตโนมัติ ไม่มีการตัดเงิน)"
    )
    return {
        "status": "success",
        "instant_activated": True,
        "order_id": order_id,
        "order_status": "approved",
        "plan": "trial",
        "plan_name": plan_info["name"],
        "badge": "Free Trial",
        "days": 30,
        "amount": 0,
        "daily_quota": 100,
        "expire_date": expire_str,
        "expire_display": expire_display,
        "trial_claimed": True,
        "welcome_message": welcome_msg,
        "message": welcome_msg,
    }


@billing_router.post("/api/subscription/claim-trial")
async def claim_free_trial(req: SubscriptionOrderCreateRequest):
    """รับสิทธิ์ทดลองใช้ฟรี 1 เดือน (30 วัน • ฿0) เปิดใช้ทันทีจำกัด 1 บัญชี / 1 ครั้ง"""
    return _claim_free_trial_for_user(req.username)


@billing_router.post("/api/subscription/create-order")
async def create_subscription_order(req: SubscriptionOrderCreateRequest):
    """สร้างคำสั่งซื้อแพ็กเกจสมาชิกใหม่และออกรหัส Order พร้อมข้อมูล PromptPay QR จริงของบอส และช่องทางสากล"""
    _app = _get_app()
    clean_user = req.username.strip()
    target_key = req.plan_type or req.plan_id or "pro"
    if target_key in ("pro", "pro_monthly"):
        target_key = "pro_monthly"
    elif target_key in ("founder", "founder_yearly"):
        target_key = "founder_yearly"
    elif target_key == "trial":
        return _claim_free_trial_for_user(clean_user)

    plan_info = _app.SUBSCRIPTION_PLANS.get(target_key)
    if not plan_info:
        raise HTTPException(status_code=400, detail="ไม่พบแพ็กเกจที่ระบุ")

    order_id = f"ORD-KIRA-{secrets.token_hex(4).upper()}"
    tz = timezone(timedelta(hours=7))
    now_str = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")

    _app.execute_query(
        """
        INSERT INTO subscription_orders (order_id, username, plan_type, plan_title, amount, duration_days, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'pending', ?)
        """,
        (order_id, clean_user, plan_info["id"], plan_info["name"], plan_info["price"], plan_info["duration_days"], now_str),
    )

    qr_url = _app.PROMPTPAY_QR_IMAGE
    rail = (req.payment_rail or "promptpay").strip().lower()
    if rail not in ("promptpay", "international", "international_qr", "wise_swift"):
        rail = "promptpay"

    return {
        "status": "success",
        "order_id": order_id,
        "plan": plan_info,
        "plan_name": plan_info["name"],
        "days": plan_info["duration_days"],
        "amount": plan_info["price"],
        "payment_rail": rail,
        "currency": (req.currency or "THB").upper(),
        "promptpay_number": _app.PROMPTPAY_NUMBER,
        "promptpay_name": _app.PROMPTPAY_NAME,
        "promptpay_bank": _app.PROMPTPAY_BANK,
        "promptpay_account": _app.PROMPTPAY_ACCOUNT_MASKED,
        "promptpay_account_masked": _app.PROMPTPAY_ACCOUNT_MASKED,
        "promptpay_qr_url": qr_url,
        "qr_url": qr_url,
        "international": _app.INTERNATIONAL_BANK_DETAILS,
        "message": f"สร้างคำสั่งซื้อ {order_id} สำหรับแพ็กเกจ {plan_info['name']} เรียบร้อยค่ะ กรุณาสแกน QR และแนบสลิปเพื่อเริ่มใช้งานทันที",
    }


@billing_router.post("/api/subscription/upload-slip")
async def upload_subscription_slip(req: SubscriptionSlipUploadRequest):
    """อัปโหลดสลิปหลักฐานการโอนเงิน และเปิดใช้งานสิทธิ์ Pro/Founder อัตโนมัติทันที"""
    _app = _get_app()
    order = _app.execute_query(
        "SELECT id, username, plan_type, amount, duration_days, status FROM subscription_orders WHERE order_id=?",
        (req.order_id,),
        fetch="one",
    )
    if not order:
        raise HTTPException(status_code=404, detail="ไม่พบคำสั่งซื้อนี้")

    slip_data = req.slip_image or req.slip_image_base64
    if not slip_data:
        raise HTTPException(status_code=400, detail="กรุณาแนบรูปภาพสลิปการโอนเงินค่ะ")

    username = req.username or order[1]
    plan_type = order[2]
    duration_days = order[4] or 30

    target_plan = "pro"
    if "founder" in plan_type:
        target_plan = "founder"
    elif "trial" in plan_type:
        target_plan = "trial"

    tz = timezone(timedelta(hours=7))
    now = datetime.now(tz)

    cur_exp = _app.execute_query("SELECT plan_expire_date FROM users WHERE username=?", (username,), fetch="one")
    start_dt = now
    if cur_exp and cur_exp[0]:
        try:
            prev_dt = datetime.strptime(cur_exp[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
            if prev_dt > now:
                start_dt = prev_dt
        except Exception:
            start_dt = now

    new_expire_dt = start_dt + timedelta(days=duration_days)
    new_expire_str = new_expire_dt.strftime("%Y-%m-%d %H:%M:%S")
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    expected_amount = float(order[3] or 0)

    audit_res = await _app._verify_slip_with_ai(slip_data, expected_amount=expected_amount, order_id=req.order_id)
    audit_status = audit_res.get("status", "pending_review")
    trans_ref = audit_res.get("trans_ref", "")
    conf = float(audit_res.get("confidence", 0.0))
    details_str = json.dumps(audit_res.get("details", {}), ensure_ascii=False)

    if audit_status == "rejected":
        rejection_reason = audit_res.get("reason", "สลิปไม่ถูกต้องหรือไม่พบข้อมูลการโอนเงินเข้าบัญชีคุณศิวัช รอสวัสดิ์")
        _app.execute_query(
            "UPDATE subscription_orders SET slip_image=?, status='rejected', rejection_reason=?, trans_ref=?, ai_verified=0, ai_confidence=?, ai_audit_details=?, reviewed_at=? WHERE order_id=?",
            (slip_data, rejection_reason, trans_ref, conf, details_str, now_str, req.order_id),
        )
        raise HTTPException(
            status_code=400,
            detail=f"การตรวจสอบสลิปไม่ผ่าน: {rejection_reason} กรุณาตรวจสอบและแนบสลิปจริงอีกครั้งนะคะ",
        )

    if audit_status == "approved":
        user_row = _app.execute_query("SELECT id FROM users WHERE username=?", (username,), fetch="one")
        if user_row:
            _app.execute_query(
                "UPDATE users SET plan=?, plan_expire_date=?, subscription_status='active' WHERE username=?",
                (target_plan, new_expire_str, username),
            )
        else:
            _app.execute_query(
                "INSERT INTO users (username, plan, plan_expire_date, subscription_status, points) VALUES (?, ?, ?, 'active', 0)",
                (username, target_plan, new_expire_str),
            )
        _app.execute_query(
            "UPDATE subscription_orders SET slip_image=?, status='approved', trans_ref=?, ai_verified=1, ai_confidence=?, ai_audit_details=?, reviewed_at=? WHERE order_id=?",
            (slip_data, trans_ref, conf, details_str, now_str, req.order_id),
        )
    else:
        _app.execute_query(
            "UPDATE subscription_orders SET slip_image=?, status='pending_review', trans_ref=?, ai_verified=0, ai_confidence=?, ai_audit_details=?, reviewed_at=NULL WHERE order_id=?",
            (slip_data, trans_ref, conf, details_str, req.order_id),
        )

    expire_display = new_expire_dt.strftime("%d/%m/%Y")
    if target_plan == "trial":
        welcome_msg = f"ยินดีต้อนรับสู่ **Free Trial (1 เดือน)** นะคะ ระบบเปิดสิทธิ์โควตา 100 ข้อความ/วัน พร้อมฟังก์ชันสภาผู้บริหารให้เรียบร้อยแล้วค่ะ (ใช้งานได้ถึงวันที่ {expire_display})"
        badge_name, quota = "Free Trial", 100
    elif target_plan == "founder":
        welcome_msg = f"ขอบคุณสำหรับการสนับสนุน **Founder Pass** นะคะ สิทธิ์ระดับ Pro ตลอด 365 วัน (ถึงวันที่ {expire_display}) และ Founder Badge บนโปรไฟล์เปิดใช้งานเรียบร้อยแล้วค่ะ"
        badge_name, quota = "Founder Pass", 1000
    else:
        welcome_msg = f"ยินดีต้อนรับสู่ **Kira Pro** ค่ะ ระบบเปิดสิทธิ์การใช้งาน 500 ข้อความ/วัน และเครื่องมือระดับโปรทั้งหมดให้เรียบร้อยแล้วค่ะ (ใช้งานได้ถึงวันที่ {expire_display})"
        badge_name, quota = "Kira Pro", 500

    is_approved = (audit_status == "approved")
    return {
        "status": "success" if is_approved else "pending_review",
        "order_id": req.order_id,
        "order_status": "approved" if is_approved else "pending_review",
        "plan": target_plan,
        "badge": badge_name,
        "daily_quota": quota if is_approved else None,
        "expire_date": new_expire_str if is_approved else None,
        "expire_display": expire_display if is_approved else None,
        "welcome_message": welcome_msg if is_approved else "",
        "ai_verified": is_approved,
        "message": (
            f"ตรวจสอบสลิปเรียบร้อย ยอดโอนเข้าบัญชีคุณศิวัช รอสวัสดิ์ ถูกต้อง และเปิดสิทธิ์ {badge_name} ให้เรียบร้อยแล้วค่ะ"
            if is_approved
            else "บันทึกสลิปเรียบร้อยแล้วค่ะ ระบบส่งรายการให้ผู้ดูแลระบบตรวจสอบและเปิดสิทธิ์โดยเร็วค่ะ"
        ),
    }


@billing_router.get("/api/admin/subscription/orders")
async def list_admin_subscription_orders(admin_username: Optional[str] = "boss"):
    """แดชบอร์ดแอดมิน: ดึงรายการสลิปและคำสั่งซื้อทั้งหมดที่รอการตรวจสอบ"""
    _app = _get_app()
    if admin_username and not _app.is_boss(admin_username):
        raise HTTPException(status_code=403, detail="ต้องใช้สิทธิ์ผู้สร้าง (Boss) ในการเข้าถึง")

    rows = _app.execute_query(
        "SELECT id, order_id, username, plan_type, plan_title, amount, duration_days, slip_image, status, rejection_reason, created_at, reviewed_at, ai_verified, ai_confidence, ai_audit_details, trans_ref FROM subscription_orders ORDER BY id DESC LIMIT 40",
        fetch="all",
    )
    orders = []
    if rows:
        for r in rows:
            orders.append({
                "id": r[0],
                "order_id": r[1],
                "username": r[2],
                "plan_type": r[3],
                "plan_title": r[4],
                "plan_name": r[4],
                "amount": r[5],
                "duration_days": r[6],
                "has_slip": bool(r[7]),
                "slip_image": r[7],
                "status": r[8],
                "rejection_reason": r[9],
                "created_at": r[10],
                "reviewed_at": r[11],
                "ai_verified": r[12] if len(r) > 12 and r[12] is not None else 0,
                "ai_confidence": r[13] if len(r) > 13 and r[13] is not None else 0.0,
                "ai_audit_details": r[14] if len(r) > 14 and r[14] is not None else "",
                "trans_ref": r[15] if len(r) > 15 and r[15] is not None else "",
            })
    return {
        "status": "success",
        "total": len(orders),
        "pending_count": sum(1 for o in orders if o["status"] in ("pending", "pending_review")),
        "orders": orders,
    }


@billing_router.post("/api/admin/subscription/approve")
async def approve_subscription_order(req: SubscriptionApproveRequest):
    """บอสกดอนุมัติสลิป: อัปเกรด User เป็น Pro/Founder ทันทีและคำนวณวันหมดอายุ"""
    _app = _get_app()
    if req.admin_username and not _app.is_boss(req.admin_username):
        raise HTTPException(status_code=403, detail="ต้องใช้สิทธิ์ผู้สร้าง (Boss) ในการอนุมัติ")

    order = _app.execute_query(
        "SELECT username, plan_type, duration_days FROM subscription_orders WHERE order_id=?",
        (req.order_id,),
        fetch="one",
    )
    if not order:
        raise HTTPException(status_code=404, detail="ไม่พบคำสั่งซื้อนี้")

    username, plan_type, duration_days = order[0], order[1], order[2]
    target_plan = "pro"
    if "founder" in plan_type:
        target_plan = "founder"
    elif "trial" in plan_type:
        target_plan = "trial"

    tz = timezone(timedelta(hours=7))
    now = datetime.now(tz)
    cur_exp = _app.execute_query("SELECT plan_expire_date FROM users WHERE username=?", (username,), fetch="one")
    start_dt = now
    if cur_exp and cur_exp[0]:
        try:
            prev_dt = datetime.strptime(cur_exp[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=tz)
            if prev_dt > now:
                start_dt = prev_dt
        except Exception:
            start_dt = now

    new_expire_dt = start_dt + timedelta(days=duration_days)
    new_expire_str = new_expire_dt.strftime("%Y-%m-%d %H:%M:%S")
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    user_row = _app.execute_query("SELECT id FROM users WHERE username=?", (username,), fetch="one")
    if user_row:
        _app.execute_query(
            "UPDATE users SET plan=?, plan_expire_date=?, subscription_status='active' WHERE username=?",
            (target_plan, new_expire_str, username),
        )
    else:
        _app.execute_query(
            "INSERT INTO users (username, plan, plan_expire_date, subscription_status, points) VALUES (?, ?, ?, 'active', 0)",
            (username, target_plan, new_expire_str),
        )

    _app.execute_query(
        "UPDATE subscription_orders SET status='approved', reviewed_at=? WHERE order_id=?",
        (now_str, req.order_id),
    )
    return {
        "status": "success",
        "order_id": req.order_id,
        "username": username,
        "plan": target_plan,
        "expire_date": new_expire_str,
        "message": f"อนุมัติสิทธิ์ {target_plan.upper()} ให้กับ {username} สำเร็จเรียบร้อยค่ะ หมดอายุวันที่ {new_expire_str}",
    }


@billing_router.post("/api/admin/subscription/reject")
async def reject_subscription_order(req: SubscriptionRejectRequest):
    """บอสปฏิเสธสลิปพร้อมระบุเหตุผล"""
    _app = _get_app()
    if req.admin_username and not _app.is_boss(req.admin_username):
        raise HTTPException(status_code=403, detail="ต้องใช้สิทธิ์ผู้สร้าง (Boss) ในการปฏิเสธ")

    order = _app.execute_query(
        "SELECT username FROM subscription_orders WHERE order_id=?",
        (req.order_id,),
        fetch="one",
    )
    if not order:
        raise HTTPException(status_code=404, detail="ไม่พบคำสั่งซื้อนี้")

    username = order[0]
    tz = timezone(timedelta(hours=7))
    now_str = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")
    _app.execute_query(
        "UPDATE subscription_orders SET status='rejected', rejection_reason=?, reviewed_at=? WHERE order_id=?",
        (req.reason, now_str, req.order_id),
    )
    _app.execute_query(
        "UPDATE users SET plan='free', plan_expire_date=NULL, subscription_status='inactive' WHERE username=?",
        (username,),
    )
    return {
        "status": "success",
        "order_id": req.order_id,
        "order_status": "rejected",
        "message": f"ปฏิเสธคำสั่งซื้อ {req.order_id} เรียบร้อยแล้วค่ะ",
    }
