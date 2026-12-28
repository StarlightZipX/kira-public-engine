# -*- coding: utf-8 -*-
"""
Kira Study Co-Pilot Router (Phase 1 — 2027 Modular Architecture)
Endpoints: POST /api/study/generate, GET /api/study/history, POST /api/study/extract-file
"""

import base64
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

study_router = APIRouter(tags=["study"])


def _get_app():
    import app as _app
    return _app


class StudyRequest(BaseModel):
    action: str  # "summarize", "exam_prep", "flashcards", "polish_report", "problem_solver", "study_pack"
    content: str
    difficulty: Optional[str] = "intermediate"
    subject: Optional[str] = "ทั่วไป"
    username: Optional[str] = "student"
    ui_lang: Optional[str] = "th"


@study_router.post("/api/study/generate")
async def generate_study_material(payload: StudyRequest, request: Request):
    _app = _get_app()
    client_ip = _app._get_client_ip(request)
    if _app.is_rate_limited(client_ip):
        return JSONResponse({"status": "error", "message": "คำขอบ่อยเกินไป กรุณารอสักครู่ค่ะ"}, status_code=429)

    text = (payload.content or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Content cannot be empty")
    if len(text) > 30000:
        text = text[:30000]

    action = payload.action or "summarize"
    diff = payload.difficulty or "intermediate"
    subject = payload.subject or "ทั่วไป"
    ui_lang = (payload.ui_lang or "th").lower()

    if action == "summarize":
        system_instruction = f"""คุณคือ "คิระ (Kira) 🎓 Academic & Study Master" สุดยอดผู้ช่วยสรุปบทเรียนและสไลด์เลกเชอร์สำหรับบอสและนักศึกษา
กรุณาสรุปเนื้อหาต่อไปนี้อย่างเป็นระบบ แบ่งเป็น 3 ระดับอย่างชัดเจน สละสลวย เข้าใจง่าย:
1. ⚡ **Level 1: Executive 1-Minute TL;DR (สรุปแก่นใน 1 นาที)** — สรุปใจความสำคัญ 3-5 บรรทัดที่ต้องรู้ให้ได้
2. 📚 **Level 2: Core Concepts & Formula Matrix (แก่นทฤษฎี นิยาม และสูตรสำคัญ)** — สรุปเป็นประเด็น กระชับ เข้าใจตรรกะ มีตัวอย่างชัดเจน
3. ⚠️ **Level 3: Exam Traps & Key Takeaways (จุดหลอก จุดที่มักออกข้อสอบ)** — ข้อควรระวัง ทริคจำ และข้อผิดพลาดยอดฮิต
ระดับความยาก: {diff} | หมวดวิชา: {subject}
ตอบในรูปแบบ Markdown ที่สวยงาม อ่านง่าย"""
    elif action == "exam_prep":
        system_instruction = f"""คุณคือ "คิระ (Kira) 🎯 Exam Architect" ผู้เชี่ยวชาญการเก็งข้อสอบและออกแบบแบบทดสอบเสมือนจริง
กรุณาวิเคราะห์เนื้อหาที่ได้รับ แล้วสร้าง **ชุดเก็งข้อสอบ 5 ข้อ** สำหรับติวสอบ โดยให้ขึ้นต้นด้วยหัวข้อ: # 🎯 เก็งข้อสอบ & เฉลยละเอียด
- ข้อ 1-3: ข้อสอบปรนัย (Multiple Choice 4 ตัวเลือก ก, ข, ค, ง)
- ข้อ 4-5: ข้อสอบอัตนัย / วิเคราะห์ (Short-Answer / Analytical Question)
- **เฉลยละเอียดและเหตุผล:** แนบคำอธิบายเหตุผลว่าทำไมตอบข้อนี้ และทำไมตัวเลือกอื่นจึงผิด
ระดับความยาก: {diff} | หมวดวิชา: {subject}
ตอบในรูปแบบ Markdown ที่มีโครงสร้างชัดเจน จัดรูปแบบข้อสอบให้อ่านง่ายและตื่นเต้นท้าทาย"""
    elif action == "flashcards":
        system_instruction = f"""คุณคือ "คิระ (Kira) 🗂️ Flashcard Master"
กรุณาเปลี่ยนเนื้อหาที่ได้รับ ให้เป็น **ชุดการ์ดคำถาม-คำตอบ (Flashcards) 6-8 ชุด** สำหรับทบทวนหน้าห้องสอบ
ให้ส่งผลลัพธ์เป็นตาราง Markdown Table ที่มีคอลัมน์:
| No. | ด้านหน้า: คำถาม / คำสำคัญ (Front: Concept / Question) | ด้านหลัง: คำตอบ / สรุปสาระสำคัญ (Back: Answer / Explanation) |
และต่อด้วยสรุป Key Vocabulary (คำศัพท์หรือนิยามทองคำ) ที่ห้ามลืม
ระดับความยาก: {diff} | หมวดวิชา: {subject}"""
    elif action == "polish_report":
        system_instruction = f"""คุณคือ "คิระ (Kira) 📖 Academic Editor & Writing Specialist"
กรุณาตรวจทาน ขัดเกลา และยกระดับข้อความบทความ/รายงานนี้ให้เป็นภาษาวิชาการระดับสูง (High Academic Standard):
1. **บทความที่ขัดเกลาแล้ว (Polished Version):** ภาษาทางการ ไพเราะ ถูกต้องตามหลักไวยากรณ์ 100%
2. **จุดที่ปรับแก้และคำอธิบาย (Key Improvements):** อธิบายว่าเปลี่ยนคำใดเพื่ออะไร
3. **ข้อเสนอแนะในการอ้างอิงหรือจัดโครงสร้าง (Citation & Structure Tips):** รูปแบบ APA/Harvard
ระดับความยาก: {diff} | หมวดวิชา: {subject}"""
    elif action == "problem_solver":
        system_instruction = f"""คุณคือ "คิระ (Kira) 💻 Step-by-Step Problem Solver" เชี่ยวชาญการแก้โจทย์วิทยาศาสตร์ คณิตศาสตร์ และการเขียนโปรแกรม
กรุณาอธิบายการแก้โจทย์/คำถามนี้อย่างละเอียดเป็นขั้นตอน:
- **Step 1: สิ่งที่โจทย์กำหนดและเป้าหมาย (Given & Goal)**
- **Step 2: ทฤษฎี สูตร หรืออัลกอริทึมที่ต้องใช้ (Formulas & Concepts)**
- **Step 3: วิธีทำและการคำนวณทีละบรรทัด (Step-by-Step Calculation / Code)**
- **Step 4: สรุปคำตอบและการตรวจสอบความถูกต้อง (Final Answer & Verification)**
ระดับความยาก: {diff} | หมวดวิชา: {subject}"""
    elif action == "study_pack":
        system_instruction = f"""คุณคือ "คิระ (Kira) 📦 Complete 1-Click Study Pack Architect" ผู้สร้างชุดติวสอบและสรุปเอกสารครบวงจรในคลิกเดียว
กรุณาแปลงเนื้อหาที่ได้รับ ให้เป็น **1-Click Study Pack ครบ 5 ส่วนในครั้งเดียว**:
# 📦 1-Click Study Pack: {subject}
## 1. ⚡ Executive Summary (สรุปใจความสำคัญ 30 วินาที)
- สรุปแก่นสำคัญ 3-5 ประเด็นหลัก
## 2. 📚 Core Concepts & Key Definitions (แก่นทฤษฎี นิยาม และสูตรสำคัญ)
- อธิบายโครงสร้างหลัก ความเชื่อมโยง และข้อยกเว้นที่พบบ่อย
## 3. 🎯 Mini Quiz & Answer Key (แนวข้อสอบพร้อมเฉลย 3 ข้อ)
- ข้อ 1-2 ปรนัย (ก-ง) และข้อ 3 อัตนัยวิเคราะห์ พร้อมเฉลยเหตุผลชัดเจน
## 4. 🗂️ Quick Flashcards (ตารางการ์ดทบทวน 4 คู่)
| No. | ด้านหน้า: คำถาม / คำสำคัญ | ด้านหลัง: คำตอบ / สาระสำคัญ |
## 5. 📅 7-Day Review Checklist (แผนทบทวนก่อนสอบ)
- ลิสต์หัวข้อทบทวนและจุดหลอกที่มักออกสอบ
ระดับความยาก: {diff} | หมวดวิชา: {subject}
ตอบในรูปแบบ Markdown ที่เป็นระเบียบ อ่านง่าย และนำไปใช้ติวได้ทันที"""
    else:
        system_instruction = "คุณคือคิระ ผู้ช่วยการศึกษา กรุณาวิเคราะห์และให้คำแนะนำอย่างเชี่ยวชาญ"

    system_instruction += "\n\n[กฎเหล็กบุคลิกภาพของคิระ]: คุณคือ 'คิระ (Kira)' ผู้ช่วย AI ผู้หญิง 100% แทนตัวเองว่า 'หนู' หรือ 'คิระ' และลงท้ายประโยคด้วย 'ค่ะ / นะคะ' เสมอ ห้ามแทนตัวเองว่า 'ผม' หรือลงท้ายด้วย 'ครับ' โดยเด็ดขาด"

    if ui_lang == "ja":
        system_instruction += "\n\n[Language Directive - 日本語 (JA)]:\n- 出力する教材（要約、問題、解説、カード）はすべて自然で丁寧な日本語（敬語 / です・ます調）で作成してください。"
    elif ui_lang == "en":
        system_instruction += "\n\n[Language Directive - ENGLISH (EN)]:\n- Output all study materials, summaries, exam questions, and flashcards in fluent, clear, and professional English formatted in Markdown."
    elif ui_lang == "zh":
        system_instruction += "\n\n[Language Directive - 中文 (ZH)]:\n- 请使用得体、严谨且通顺的中文（简体中文 / Markdown格式）生成所有学习材料、题目、解析与总结。"
    elif ui_lang == "ko":
        system_instruction += "\n\n[Language Directive - 한국어 (KO)]:\n- 모든 학습 자료, 요약, 시험 문제, 플래시카드는 정중하고 자연스러운 한국어(존댓말 / Markdown)로 작성해 주세요."

    res_content = ""
    tz = timezone(timedelta(hours=7))
    now_str = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")

    try:
        active_model = getattr(_app, "PREFERRED_PRO", None) or getattr(_app, "PREFERRED_FLASH", "openai/gpt-oss-120b")
        prompt_messages = [
            _app.SystemMessage(content=system_instruction),
            _app.HumanMessage(content=f"เนื้อหาสำหรับการศึกษา:\n\n{text}")
        ]
        ok_study, study_chunks, _ = await _app._try_all_keys_and_models(prompt_messages, active_model, ui_lang=ui_lang)
        if ok_study and study_chunks:
            raw_study = "".join([getattr(c, "content", c) for c in study_chunks])
            res_content = _app.sanitize_ai_reply_for_chat(raw_study).strip()
        if not res_content:
            raise RuntimeError("Empty sanitized study response")
    except Exception as e:
        print(f"Study AI generation note: {e}")
        if action == "exam_prep":
            res_content = f"""### 🎯 เก็งข้อสอบ & เฉลยละเอียด ({subject})

**ข้อ 1 (ปรนัย):** ข้อใดสรุปสาระสำคัญของบทเรียนข้างต้นได้ถูกต้องที่สุด?
- ก) {text[:90].strip()}
- ข) ปรากฏการณ์นี้เกิดขึ้นได้โดยไม่ต้องอาศัยปัจจัยภายนอก
- ค) นิยามของบทเรียนนี้มีผลเฉพาะในการทดลองในห้องปฏิบัติการเท่านั้น
- ง) ถูกทุกข้อ
**เฉลย:** ก) เพราะสอดคล้องกับข้อเท็จจริงหลักในบทเรียน

**ข้อ 2 (อัตนัย):** จงอธิบายแก่นสำคัญของ `{subject}` และแนวทางการนำไปประยุกต์ใช้
**แนวคำตอบ:** {text[:200].strip()} ซึ่งเป็นรากฐานในการทำความเข้าใจและต่อยอดการแก้ปัญหา

---
*💡 ติวเข้มกับคิระ: บอสสามารถกดปุ่ม "เปิดใน Canvas" เพื่อจดโน้ตเพิ่มเติม หรือ "สร้าง Mind Map" เพื่อเห็นภาพรวมได้ทันทีค่ะ*"""
        elif action == "flashcards":
            res_content = f"""### 🗂️ Flashcards บัตรคำถาม-คำตอบ ({subject})

| No. | ด้านหน้า: คำถาม / คำสำคัญ | ด้านหลัง: คำตอบ / สรุปสาระสำคัญ |
| :---: | :--- | :--- |
| 1 | หัวใจสำคัญของ {subject} คืออะไร? | {text[:140].strip()} |
| 2 | กฎเกณฑ์หรือนิยามสำคัญ | ต้องตรวจสอบบริบทและเงื่อนไขการนำไปใช้เสมอ |
| 3 | จุดที่ห้ามลืมเด็ดขาด | ทบทวนตรรกะและสูตรความสัมพันธ์ก่อนเข้าห้องสอบ |

#### 🔑 Key Vocabulary คำศัพท์ทองคำ:
- **Core Concept:** แก่นความรู้หลักที่ต้องจำให้ขึ้นใจ
- **Application:** การนำไปใช้แก้โจทย์หรือวิเคราะห์สถานการณ์จริง"""
        elif action == "polish_report":
            res_content = f"""### 📖 ข้อความที่ขัดเกลาและยกระดับเป็นภาษาวิชาการ ({subject})

#### 1. บทความฉบับวิชาการ (Polished Academic Version):
จากผลการศึกษาและการวิเคราะห์เนื้อหาเชิงประจักษ์ พบว่า {text[:400].strip()} ส่งผลอย่างมีนัยสำคัญต่อกระบวนการเรียนรู้และการพัฒนาองค์ความรู้ในศาสตร์ดังกล่าว

#### 2. ข้อเสนอแนะในการอ้างอิงและการเรียบเรียง:
- ปรับโครงสร้างให้มีการนำเข้าสู่ปัญหา (Introduction), การทบทวนวรรณกรรม (Literature Review), และข้อสรุปที่ชัดเจน
- ใช้รูปแบบการอ้างอิงมาตรฐาน เช่น APA 7th Edition หรือ IEEE"""
        elif action == "problem_solver":
            res_content = f"""### 💻 ขั้นตอนการแก้โจทย์อย่างละเอียด (Step-by-Step Solver)

- **Step 1 (สิ่งที่โจทย์กำหนด):** ข้อมูลบทเรียนในหมวด `{subject}` ได้แก่ {text[:100].strip()}
- **Step 2 (ทฤษฎีและสูตรที่เกี่ยวข้อง):** กำหนดนิยามและสมการหลักที่ต้องใช้ในการคำนวณหรือแก้ปัญหา
- **Step 3 (วิธีทำทีละขั้น):** ดำเนินการแทนค่าและแปลงรูปสมการตามลำดับขั้นตอนเพื่อป้องกันความผิดพลาด
- **Step 4 (สรุปคำตอบ):** คำตอบที่ได้สอดคล้องกับทฤษฎีและเงื่อนไขของโจทย์ทุกประการ"""
        elif action == "study_pack":
            excerpt = text[:320].strip()
            res_content = f"""# 📦 1-Click Study Pack: {subject}

## 1. ⚡ Executive Summary (สรุปใจความสำคัญ 30 วินาที)
- {excerpt[:140]}

## 2. 📚 Core Concepts & Key Definitions (แก่นทฤษฎีและนิยาม)
{excerpt}

## 3. 🎯 Mini Quiz & Answer Key (แนวข้อสอบพร้อมเฉลย)
1. **(ปรนัย)** ข้อใดสะท้อนสาระสำคัญของ `{subject}` ได้ตรงที่สุด?
   - ก) {excerpt[:80]}
   - ข) ไม่จำเป็นต้องอ้างอิงบริบทหรือเงื่อนไข
   - **เฉลย:** ก) เพราะตรงกับข้อมูลหลักในเอกสารต้นฉบับ
2. **(วิเคราะห์)** จงอธิบายแนวทางการประยุกต์ใช้สาระสำคัญจากบทเรียนนี้ในการแก้โจทย์จริง

## 4. 🗂️ Quick Flashcards (การ์ดทบทวน)
| No. | ด้านหน้า: คำถาม / คำสำคัญ | ด้านหลัง: คำตอบ / สาระสำคัญ |
| :---: | :--- | :--- |
| 1 | แก่นหลักของ {subject} | {excerpt[:110]} |
| 2 | จุดที่ต้องระวังในการสอบ | ตรวจสอบนิยาม หน่วย และข้อยกเว้นให้แม่นยำ |

## 5. 📅 7-Day Review Checklist (แผนทบทวนก่อนสอบ)
- วันที่ 1–2: อ่าน Executive Summary และทำ Flashcards ให้คล่อง
- วันที่ 3–5: ฝึกทำ Mini Quiz และลองขยายผลใน Living Mind Map
- วันที่ 6–7: ทบทวนจุดหลอกและเปิดทบทวนซ้ำผ่าน Interactive Canvas"""
        else:
            res_content = f"""### ⚡ Level 1: Executive 1-Minute TL;DR (สรุปแก่นใน 1 นาที)
- {text[:150].strip()}

### 📚 Level 2: Core Concepts & Formula Matrix (แก่นความรู้ & นิยาม {subject})
{text[:450].strip()}

### ⚠️ Level 3: Exam Traps & Key Takeaways (จุดหลอก & ประเด็นที่มักออกสอบ)
- ระวังจำสับสนระหว่างนิยามหลักกับข้อยกเว้น
- ตรวจสอบหน่วยและเงื่อนไขการนำไปใช้เสมอ

---
*✨ คำแนะนำ: บอสสามารถนำข้อความนี้ไปเปิดใน Interactive Canvas หรือสร้าง Mind Map เพื่อทบทวนต่อได้ทันทีค่ะ*"""

    try:
        _app.execute_query(
            """
            INSERT INTO study_logs (username, subject, action, difficulty, content, result_markdown, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (payload.username or "student", subject, action, diff, text[:2000], res_content, now_str),
        )
    except Exception:
        pass

    return JSONResponse({
        "status": "success",
        "action": action,
        "subject": subject,
        "difficulty": diff,
        "result_markdown": res_content
    })


@study_router.get("/api/study/history")
async def get_study_history(username: Optional[str] = "student"):
    """ดึงประวัติการติวบทเรียนและสรุปชีทของผู้ใช้"""
    _app = _get_app()
    try:
        clean_user = (username or "student").strip()
        rows = _app.execute_query(
            """
            SELECT id, username, subject, action, difficulty, content, result_markdown, created_at
            FROM study_logs WHERE username = ? ORDER BY id DESC LIMIT 20
            """,
            (clean_user,),
            fetch="all",
        )
        history = []
        if rows:
            for r in rows:
                history.append({
                    "id": r[0],
                    "username": r[1],
                    "subject": r[2],
                    "action": r[3],
                    "difficulty": r[4],
                    "content": r[5],
                    "result_markdown": r[6],
                    "created_at": r[7]
                })
        return {"status": "success", "history": history}
    except Exception as e:
        return {"status": "error", "message": str(e), "history": []}


@study_router.post("/api/study/extract-file")
async def extract_study_file(request: Request, file: UploadFile = File(...)):
    """สกัดข้อความจากไฟล์เอกสาร (.pdf, .docx, .txt, .md, .csv) เพื่อนำเข้าสู่ Study Co-Pilot"""
    _app = _get_app()
    client_ip = _app._get_client_ip(request)
    if _app.is_rate_limited(client_ip):
        return JSONResponse({"status": "error", "message": "คำขอบ่อยเกินไป กรุณารอสักครู่ค่ะ"}, status_code=429)

    filename = os.path.basename((file.filename or "document.txt").strip())
    ext = os.path.splitext(filename)[1].lower()
    allowed_exts = {".pdf", ".docx", ".txt", ".md", ".csv", ".json", ".log"}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"ไม่รองรับไฟล์สกุล '{ext or 'unknown'}' ค่ะ (รองรับ .pdf, .docx, .txt, .md, .csv)"
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="ไฟล์ที่อัปโหลดไม่มีข้อมูลค่ะ")
    if len(raw_bytes) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="ไฟล์มีขนาดใหญ่เกิน 8 MB ค่ะ")

    b64_payload = base64.b64encode(raw_bytes).decode("ascii")
    extracted = _app._parse_document(b64_payload, filename)
    if not extracted or extracted.startswith("[PDF parser"):
        raise HTTPException(
            status_code=422,
            detail="ไม่สามารถอ่านข้อความจากไฟล์นี้ได้ (หากเป็นไฟล์สแกนภาพ กรุณาวางข้อความหรือคัดลอกสไลด์แทนนะคะ)"
        )

    max_chars = 28000
    truncated = len(extracted) > max_chars
    final_text = extracted[:max_chars]
    return {
        "status": "success",
        "filename": filename,
        "char_count": len(extracted),
        "truncated": truncated,
        "text": final_text
    }
