# -*- coding: utf-8 -*-
"""
Kira Receipt Scanner & Expense Ledger Router (Phase 1 — KEPT per Boss directive)
Endpoints: POST /api/receipts/scan, GET /api/receipts/history,
           DELETE /api/receipts/{entry_id}, GET /api/receipts/export-csv
"""

import asyncio
import csv
import io
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

receipts_router = APIRouter(tags=["receipts"])


def _get_app():
    import app as _app
    return _app


class ReceiptScanRequest(BaseModel):
    username: Optional[str] = "guest"
    image_base64: Optional[str] = ""
    note_text: Optional[str] = ""
    entry_type: Optional[str] = "auto"  # "auto", "expense", "income"
    manual_amount: Optional[float] = None
    manual_merchant: Optional[str] = ""
    manual_category: Optional[str] = ""
    tx_date: Optional[str] = ""
    tx_time: Optional[str] = ""
    ref_no: Optional[str] = ""
    save_entry: Optional[bool] = True
    ui_lang: Optional[str] = "th"


_RECEIPT_CATEGORY_RULES = [
    ("รายรับ", ("รายรับ", "เงินเดือน", "โอนเข้า", "ได้รับเงิน", "คอมมิชชั่น", "คืนเงิน", "ปันผล", "salary", "income", "refund", "deposit", "payout")),
    ("อาหารและเครื่องดื่ม", ("อาหาร", "ข้าว", "กาแฟ", "ชา", "น้ำ", "เครื่องดื่ม", "ขนม", "คาเฟ่", "cafe", "coffee", "amazon", "starbucks", "kfc", "mcdonald", "7-eleven", "เซเว่น", "grabfood", "lineman", "foodpanda", "robinhood", "meal", "lunch", "dinner", "breakfast", "restaurant")),
    ("เดินทาง", ("เดินทาง", "รถ", "น้ำมัน", "bts", "mrt", "แท็กซี่", "แกร็บ", "grab", "bolt", "ทางด่วน", "ที่จอดรถ", "เครื่องบิน", "รถไฟ", "ptt", "bangchak", "shell", "taxi", "fuel", "gas", "transport", "flight", "parking")),
    ("บิลและสาธารณูปโภค", ("ค่าไฟ", "ค่าน้ำ", "ค่าเน็ต", "อินเทอร์เน็ต", "มือถือ", "โทรศัพท์", "ค่าเช่า", "บิล", "ais", "true", "dtac", "mea", "pea", "electric", "water", "internet", "rent", "utility", "bill")),
    ("สุขภาพ", ("ยา", "โรงพยาบาล", "คลินิก", "หมอ", "ทันตกรรม", "ฟิตเนส", "pharmacy", "hospital", "clinic", "doctor", "medical", "health", "boots", "watsons")),
    ("ช้อปปิ้ง", ("ช้อปปิ้ง", "ซื้อของ", "เสื้อผ้า", "ของใช้", "shopee", "lazada", "tiktok", "central", "lotus", "bigc", "makro", "ikea", "shopping", "store", "mall")),
]


def _sanitize_csv_cell(val: Any) -> str:
    s = str(val if val is not None else "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def _classify_receipt_text(text_blob: str, entry_type_pref: str = "auto") -> tuple:
    low = (text_blob or "").lower()
    income_kw = _RECEIPT_CATEGORY_RULES[0][1]
    inferred_type = "income" if any(k in low for k in income_kw) else "expense"
    if entry_type_pref in ("expense", "income"):
        inferred_type = entry_type_pref

    for cat_name, keywords in _RECEIPT_CATEGORY_RULES:
        if cat_name == "รายรับ" and inferred_type != "income":
            continue
        if any(k in low for k in keywords):
            return inferred_type, cat_name

    if inferred_type == "income":
        return "income", "รายรับ"
    return "expense", "โอนเงิน/ทั่วไป"


def _heuristic_parse_receipt(note_text: str, entry_type_pref: str = "auto", now_dt: Optional[datetime] = None) -> dict:
    tz = timezone(timedelta(hours=7))
    now_dt = now_dt or datetime.now(tz)
    raw = (note_text or "").strip()

    amount = 0.0
    tagged_matches = re.findall(
        r"(?:฿|thb|บาท|จำนวน|ยอด(?:โอน|ชำระ|เงิน)?|รวม|total|amount)\s*[:=]?\s*([0-9]{1,7}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)|([0-9]{1,7}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)\s*(?:บาท|thb|฿)",
        raw,
        flags=re.IGNORECASE,
    )
    for g1, g2 in tagged_matches:
        token = (g1 or g2 or "").replace(",", "").strip()
        if token:
            try:
                val = float(token)
                if 0 < val < 100_000_000:
                    amount = val
                    break
            except ValueError:
                pass

    if amount <= 0 and raw:
        plain_nums = re.findall(r"(?<![0-9\-])([0-9]{1,6}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)(?![0-9])", raw)
        for p in plain_nums:
            cleaned = p.replace(",", "")
            if len(cleaned.split(".")[0]) >= 7 and "." not in cleaned:
                continue
            try:
                val = float(cleaned)
                if 0 < val <= 10_000_000:
                    amount = val
                    break
            except ValueError:
                pass

    ref_match = re.search(r"(?:ref|reference|เลขที่อ้างอิง|อ้างอิง)\s*[:#.]?\s*([A-Za-z0-9\-]{4,32})", raw, flags=re.IGNORECASE)
    ref_no = ref_match.group(1) if ref_match else ""

    date_match = re.search(r"\b(20[2-9][0-9]-[01][0-9]-[0-3][0-9])\b", raw)
    tx_date = date_match.group(1) if date_match else now_dt.strftime("%Y-%m-%d")

    time_match = re.search(r"\b([0-2]?[0-9]:[0-5][0-9])\b", raw)
    tx_time = time_match.group(1).zfill(5) if time_match else now_dt.strftime("%H:%M")

    inferred_type, category = _classify_receipt_text(raw, entry_type_pref)

    merchant_clean = re.sub(r"(?:฿|thb|บาท|จำนวน|ยอดเงิน|ยอดโอน)", " ", raw, flags=re.IGNORECASE)
    merchant_clean = re.sub(r"\b[0-9]{1,7}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?\b", " ", merchant_clean)
    merchant_clean = re.sub(r"\s+", " ", merchant_clean).strip(" -:|,")
    merchant = merchant_clean[:60] if merchant_clean else ("รายรับจากการโอน" if inferred_type == "income" else "รายการสลิป/ใบเสร็จ")

    return {
        "entry_type": inferred_type,
        "amount": round(amount, 2),
        "merchant": merchant,
        "category": category,
        "tx_date": tx_date,
        "tx_time": tx_time,
        "ref_no": ref_no,
        "summary": f"{merchant} ({category}) — {amount:,.2f} บาท",
    }


def _parse_receipt_ai_json(raw_text: str) -> dict:
    if not raw_text:
        return {}
    cleaned = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def _get_user_expense_summary(username: str) -> dict:
    _app = _get_app()
    tz = timezone(timedelta(hours=7))
    now_dt = datetime.now(tz)
    today_str = now_dt.strftime("%Y-%m-%d")
    month_prefix = now_dt.strftime("%Y-%m")

    rows = _app.execute_query(
        "SELECT entry_type, amount, category, tx_date, created_at FROM user_expense_logs WHERE username = ?",
        (username,),
        fetch="all",
    ) or []

    today_expense = 0.0
    month_expense = 0.0
    month_income = 0.0
    cat_totals: Dict[str, float] = {}

    for r in rows:
        e_type = (r[0] or "expense").lower()
        try:
            amt = float(r[1] or 0.0)
        except (TypeError, ValueError):
            amt = 0.0
        cat = (r[2] or "โอนเงิน/ทั่วไป").strip()
        d_str = (r[3] or (r[4][:10] if r[4] else "")).strip()

        if e_type == "expense":
            if d_str == today_str:
                today_expense += amt
            if d_str.startswith(month_prefix):
                month_expense += amt
                cat_totals[cat] = cat_totals.get(cat, 0.0) + amt
        elif e_type == "income":
            if d_str.startswith(month_prefix):
                month_income += amt

    breakdown = [
        {"category": k, "total": round(v, 2)}
        for k, v in sorted(cat_totals.items(), key=lambda x: x[1], reverse=True)[:6]
    ]
    return {
        "today_expense": round(today_expense, 2),
        "month_expense": round(month_expense, 2),
        "month_income": round(month_income, 2),
        "month_net": round(month_income - month_expense, 2),
        "entry_count": len(rows),
        "month_label": month_prefix,
        "category_breakdown": breakdown,
    }


@receipts_router.post("/api/receipts/scan")
async def scan_and_save_receipt(payload: ReceiptScanRequest, request: Request):
    """สแกนสลิป/ใบเสร็จหรือข้อความค่าใช้จ่ายด้วย AI Vision พร้อมลงบัญชีรายรับ-รายจ่ายส่วนตัวอัตโนมัติ"""
    _app = _get_app()
    client_ip = _app._get_client_ip(request)
    if _app.is_rate_limited(client_ip):
        return JSONResponse({"status": "error", "message": "คำขอบ่อยเกินไป กรุณารอสักครู่ค่ะ"}, status_code=429)

    clean_user = (payload.username or "guest").strip() or "guest"
    img_raw = (payload.image_base64 or "").strip()
    note_text = (payload.note_text or "").strip()[:4000]
    has_manual = payload.manual_amount is not None and float(payload.manual_amount) > 0

    if not img_raw and not note_text and not has_manual:
        raise HTTPException(status_code=400, detail="กรุณาแนบภาพสลิป/ใบเสร็จ หรือพิมพ์รายการค่าใช้จ่ายก่อนนะคะ")

    if img_raw:
        b64_part = img_raw.split(",", 1)[1] if "," in img_raw else img_raw
        if len(b64_part) > 10_500_000:
            raise HTTPException(status_code=413, detail="ภาพสลิปมีขนาดใหญ่เกิน 8 MB ค่ะ")
        if not img_raw.startswith("data:"):
            img_raw = f"data:image/jpeg;base64,{img_raw}"

    tz = timezone(timedelta(hours=7))
    now_dt = datetime.now(tz)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

    parsed = _heuristic_parse_receipt(note_text, payload.entry_type or "auto", now_dt)
    ai_used = False

    has_any_key = bool(getattr(_app, "OPENROUTER_API_KEYS", None) or getattr(_app, "GROQ_API_KEYS", None) or getattr(_app, "GEMINI_API_KEYS", None))
    should_call_ai = has_any_key and (bool(img_raw) or (bool(note_text) and parsed["amount"] <= 0 and not has_manual))

    if should_call_ai:
        prompt_text = (
            "คุณคือผู้ช่วยอ่านสลิปและใบเสร็จสำหรับทำบัญชีรายรับ-รายจ่ายส่วนบุคคล\n"
            "วิเคราะห์ข้อมูลที่แนบมา แล้วตอบกลับเป็น JSON Object เพียงก้อนเดียว (ห้ามมีข้อความอื่นนอก JSON):\n"
            "{\n"
            '  "entry_type": "expense" หรือ "income",\n'
            '  "amount": ตัวเลขจำนวนเงินทศนิยม เช่น 145.00,\n'
            '  "merchant": "ชื่อร้านค้า หรือผู้รับโอน/ผู้โอน",\n'
            '  "category": "อาหารและเครื่องดื่ม | เดินทาง | บิลและสาธารณูปโภค | ช้อปปิ้ง | สุขภาพ | รายรับ | โอนเงิน/ทั่วไป",\n'
            '  "tx_date": "YYYY-MM-DD (ถ้าไม่พบให้ใช้ ' + now_dt.strftime("%Y-%m-%d") + ')",\n'
            '  "tx_time": "HH:MM",\n'
            '  "ref_no": "เลขที่อ้างอิงถ้ามี หรือว่างไว้",\n'
            '  "summary": "สรุปสั้น 1 บรรทัด"\n'
            "}\n"
            + (f"\nบันทึกเพิ่มเติมจากผู้ใช้: {note_text}" if note_text else "")
        )
        try:
            if img_raw:
                msg_content: Any = [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": {"url": img_raw}},
                ]
                active_model = getattr(_app, "PREFERRED_VISION", None) or getattr(_app, "PREFERRED_PRO", None) or "qwen/qwen2.5-vl-72b-instruct"
            else:
                msg_content = prompt_text
                active_model = getattr(_app, "PREFERRED_FLASH", None) or getattr(_app, "PREFERRED_PRO", None) or "openai/gpt-oss-120b"

            ok_ai, chunks, _ = await asyncio.wait_for(
                _app._try_all_keys_and_models([_app.HumanMessage(content=msg_content)], active_model, ui_lang=(payload.ui_lang or "th").lower()),
                timeout=16.0,
            )
            if ok_ai and chunks:
                raw_ai = "".join([getattr(c, "content", c) for c in chunks])
                ai_json = _parse_receipt_ai_json(raw_ai)
                if ai_json:
                    ai_used = True
                    try:
                        ai_amt = float(str(ai_json.get("amount", 0)).replace(",", ""))
                        if ai_amt > 0:
                            parsed["amount"] = round(ai_amt, 2)
                    except (TypeError, ValueError):
                        pass
                    if ai_json.get("entry_type") in ("expense", "income") and payload.entry_type not in ("expense", "income"):
                        parsed["entry_type"] = ai_json["entry_type"]
                    if ai_json.get("merchant"):
                        parsed["merchant"] = str(ai_json["merchant"]).strip()[:80]
                    if ai_json.get("category"):
                        parsed["category"] = str(ai_json["category"]).strip()[:40]
                    if ai_json.get("tx_date") and re.match(r"^\d{4}-\d{2}-\d{2}$", str(ai_json["tx_date"]).strip()):
                        parsed["tx_date"] = str(ai_json["tx_date"]).strip()
                    if ai_json.get("tx_time") and re.match(r"^\d{1,2}:\d{2}$", str(ai_json["tx_time"]).strip()):
                        parsed["tx_time"] = str(ai_json["tx_time"]).strip().zfill(5)
                    if ai_json.get("ref_no"):
                        parsed["ref_no"] = str(ai_json["ref_no"]).strip()[:40]
                    if ai_json.get("summary"):
                        parsed["summary"] = str(ai_json["summary"]).strip()[:140]
        except Exception as _e_rcpt:
            print(f"Receipt AI fallback notice: {_e_rcpt}")

    if payload.entry_type in ("expense", "income"):
        parsed["entry_type"] = payload.entry_type
    if payload.manual_amount is not None and float(payload.manual_amount) >= 0:
        parsed["amount"] = round(float(payload.manual_amount), 2)
    if (payload.manual_merchant or "").strip():
        parsed["merchant"] = payload.manual_merchant.strip()[:80]
    if (payload.manual_category or "").strip():
        parsed["category"] = payload.manual_category.strip()[:40]
    if (payload.tx_date or "").strip():
        parsed["tx_date"] = payload.tx_date.strip()[:16]
    if (payload.tx_time or "").strip():
        parsed["tx_time"] = payload.tx_time.strip()[:10]
    if (payload.ref_no or "").strip():
        parsed["ref_no"] = payload.ref_no.strip()[:40]

    if parsed["entry_type"] == "income" and parsed["category"] == "โอนเงิน/ทั่วไป":
        parsed["category"] = "รายรับ"

    parsed["summary"] = f"{parsed['merchant']} ({parsed['category']}) — {parsed['amount']:,.2f} บาท"

    saved_id = None
    if payload.save_entry is not False:
        _app.execute_query(
            """INSERT INTO user_expense_logs
               (username, entry_type, amount, merchant, category, tx_date, tx_time, ref_no, raw_note, ai_summary, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                clean_user,
                parsed["entry_type"],
                float(parsed["amount"]),
                parsed["merchant"],
                parsed["category"],
                parsed["tx_date"],
                parsed["tx_time"],
                parsed["ref_no"],
                note_text[:500],
                parsed["summary"],
                now_str,
            ),
        )
        row_id = _app.execute_query(
            "SELECT id FROM user_expense_logs WHERE username = ? ORDER BY id DESC LIMIT 1",
            (clean_user,),
            fetch="one",
        )
        saved_id = row_id[0] if row_id else None

    summary = _get_user_expense_summary(clean_user)
    return {
        "status": "success",
        "saved_id": saved_id,
        "ai_used": ai_used,
        "parsed": parsed,
        "summary": summary,
    }


@receipts_router.get("/api/receipts/history")
async def get_receipts_history(username: Optional[str] = "guest", limit: int = 50):
    """ดึงประวัติรายการสลิปและสมุดบัญชีรายรับ-รายจ่ายส่วนตัว"""
    _app = _get_app()
    clean_user = (username or "guest").strip() or "guest"
    safe_limit = max(1, min(int(limit or 50), 200))
    rows = _app.execute_query(
        """SELECT id, username, entry_type, amount, merchant, category, tx_date, tx_time, ref_no, raw_note, ai_summary, created_at
           FROM user_expense_logs
           WHERE username = ?
           ORDER BY tx_date DESC, id DESC
           LIMIT ?""",
        (clean_user, safe_limit),
        fetch="all",
    ) or []

    entries = [
        {
            "id": r[0],
            "username": r[1],
            "entry_type": r[2] or "expense",
            "amount": round(float(r[3] or 0.0), 2),
            "merchant": r[4] or "",
            "category": r[5] or "โอนเงิน/ทั่วไป",
            "tx_date": r[6] or "",
            "tx_time": r[7] or "",
            "ref_no": r[8] or "",
            "raw_note": r[9] or "",
            "ai_summary": r[10] or "",
            "created_at": r[11] or "",
        }
        for r in rows
    ]
    return {
        "status": "success",
        "entries": entries,
        "summary": _get_user_expense_summary(clean_user),
    }


@receipts_router.delete("/api/receipts/{entry_id}")
async def delete_receipt_entry(entry_id: int, username: Optional[str] = "guest"):
    """ลบรายการบัญชีรายรับ-รายจ่ายของผู้ใช้ (ตรวจสอบความเป็นเจ้าของ)"""
    _app = _get_app()
    clean_user = (username or "guest").strip() or "guest"
    existing = _app.execute_query(
        "SELECT id FROM user_expense_logs WHERE id = ? AND username = ?",
        (entry_id, clean_user),
        fetch="one",
    )
    if not existing:
        raise HTTPException(status_code=404, detail="ไม่พบรายการนี้หรือไม่มีสิทธิ์ลบค่ะ")

    _app.execute_query(
        "DELETE FROM user_expense_logs WHERE id = ? AND username = ?",
        (entry_id, clean_user),
    )
    return {
        "status": "success",
        "deleted_id": entry_id,
        "summary": _get_user_expense_summary(clean_user),
    }


@receipts_router.get("/api/receipts/export-csv")
async def export_receipts_csv(username: Optional[str] = "guest"):
    """ส่งออกสมุดบัญชีรายรับ-รายจ่ายเป็นไฟล์ CSV (UTF-8 BOM รองรับ Excel ภาษาไทย 100%)"""
    _app = _get_app()
    clean_user = (username or "guest").strip() or "guest"
    rows = _app.execute_query(
        """SELECT id, tx_date, tx_time, entry_type, category, merchant, amount, ref_no, raw_note, created_at
           FROM user_expense_logs
           WHERE username = ?
           ORDER BY tx_date DESC, id DESC""",
        (clean_user,),
        fetch="all",
    ) or []

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Date", "Time", "Type", "Category", "Merchant", "Amount (THB)", "Reference No", "Note", "Logged At"])
    for r in rows:
        writer.writerow([
            r[0],
            _sanitize_csv_cell(r[1]),
            _sanitize_csv_cell(r[2]),
            _sanitize_csv_cell(r[3]),
            _sanitize_csv_cell(r[4]),
            _sanitize_csv_cell(r[5]),
            f"{float(r[6] or 0.0):.2f}",
            _sanitize_csv_cell(r[7]),
            _sanitize_csv_cell(r[8]),
            _sanitize_csv_cell(r[9]),
        ])

    safe_slug = re.sub(r"[^A-Za-z0-9_\-]", "_", clean_user)[:32] or "guest"
    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="kira_expenses_{safe_slug}.csv"'},
    )
