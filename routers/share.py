# -*- coding: utf-8 -*-
"""
Kira Social Viral Share Router (Phase 1 — 2027 Modular Architecture)
Endpoints: POST /api/share/create, GET /api/share/{share_id}, GET /share/{share_id}
"""

import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

share_router = APIRouter(tags=["share"])


def _get_app():
    import app as _app
    return _app


class ShareCreateRequest(BaseModel):
    username: Optional[str] = "guest"
    title: Optional[str] = ""
    share_type: Optional[str] = "chat"
    content: Any
    author_display_name: Optional[str] = None


@share_router.post("/api/share/create")
async def create_share_snapshot(req: ShareCreateRequest):
    """สร้าง Public Snapshot สำหรับแชร์บทสนทนาหรือผลงาน Canvas สู่โซเชียล"""
    _app = _get_app()
    try:
        share_id = "sh_" + secrets.token_hex(5)
        tz = timezone(timedelta(hours=7))
        now_str = datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")
        content_str = json.dumps(req.content, ensure_ascii=False) if not isinstance(req.content, str) else req.content
        author_name = req.author_display_name or req.username or "ผู้ใช้งาน Kira AI"
        title = req.title.strip() if req.title else "บทสนทนาและผลงานอัจฉริยะ Kira AI"

        _app.execute_query(
            """
            INSERT INTO shared_snapshots (share_id, username, title, share_type, content, author_display_name, views_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (share_id, req.username or "guest", title, req.share_type or "chat", content_str, author_name, now_str),
        )
        return {
            "status": "success",
            "share_id": share_id,
            "share_url": f"/share/{share_id}",
            "title": title,
            "share_type": req.share_type or "chat",
        }
    except Exception as e:
        return {"status": "error", "message": f"ไม่สามารถสร้างการแชร์ได้: {str(e)}"}


@share_router.get("/api/share/{share_id}")
async def get_share_data(share_id: str):
    """ดึงข้อมูล Snapshot ในรูปแบบ JSON API พร้อมนับสถิติยอดชม"""
    _app = _get_app()
    row = _app.execute_query(
        """
        SELECT share_id, username, title, share_type, content, author_display_name, views_count, created_at
        FROM shared_snapshots WHERE share_id = ?
        """,
        (share_id,),
        fetch="one",
    )
    if not row:
        raise HTTPException(status_code=404, detail="ไม่พบข้อมูลที่แชร์ หรือลิงก์นี้หมดอายุแล้ว")

    try:
        _app.execute_query("UPDATE shared_snapshots SET views_count = views_count + 1 WHERE share_id = ?", (share_id,))
    except Exception:
        pass

    try:
        parsed_content = json.loads(row[4])
    except Exception:
        parsed_content = row[4]

    return {
        "status": "success",
        "share_id": row[0],
        "username": row[1],
        "title": row[2],
        "share_type": row[3],
        "content": parsed_content,
        "author_display_name": row[5] or row[1],
        "views_count": (row[6] or 0) + 1,
        "created_at": row[7],
    }


@share_router.get("/share/{share_id}", response_class=HTMLResponse)
async def view_shared_snapshot(request: Request, share_id: str):
    """หน้า Public Web สำหรับแสดงบทสนทนาหรือผลงาน Canvas ที่แชร์มา พร้อม Meta Tags สำหรับ Facebook/Twitter"""
    _app = _get_app()
    row = _app.execute_query(
        """
        SELECT share_id, username, title, share_type, content, author_display_name, views_count, created_at
        FROM shared_snapshots WHERE share_id = ?
        """,
        (share_id,),
        fetch="one",
    )
    if not row:
        return _app.templates.TemplateResponse(
            request=request,
            name="share.html",
            context={
                "request": request,
                "not_found": True,
                "share_id": share_id,
                "title": "ไม่พบข้อมูลที่แชร์ | Kira AI",
                "excerpt": "ลิงก์นี้อาจหมดอายุหรือไม่ถูกต้อง",
                "content": None,
                "raw_content_json": "null",
                "share_type": "unknown",
                "author_display_name": "Kira AI",
                "views_count": 0,
                "created_at": "",
                "share_url": str(request.url),
            },
            status_code=404,
        )

    try:
        _app.execute_query("UPDATE shared_snapshots SET views_count = views_count + 1 WHERE share_id = ?", (share_id,))
    except Exception:
        pass

    raw_content = row[4]
    try:
        parsed_content = json.loads(raw_content)
    except Exception:
        parsed_content = raw_content

    excerpt = ""
    if row[3] == "chat" and isinstance(parsed_content, list):
        for msg in parsed_content:
            if isinstance(msg, dict) and msg.get("role") == "assistant":
                c = msg.get("content", "")
                clean_c = c.replace("#", "").replace("*", "").replace("`", "").strip()
                excerpt = clean_c[:180].replace("\n", " ")
                break
    elif row[3] == "canvas":
        excerpt = f"ผลงานอินเทอร์แอคทีฟ Interactive Canvas: {row[2]}"
    if not excerpt:
        excerpt = f"ดูผลงานและบทสนทนาอัจฉริยะที่แชร์ผ่าน Kira AI โดย {row[5] or row[1]}"

    return _app.templates.TemplateResponse(
        request=request,
        name="share.html",
        context={
            "request": request,
            "not_found": False,
            "share_id": row[0],
            "username": row[1],
            "title": row[2] or "บทสนทนาและผลงาน Kira AI",
            "share_type": row[3],
            "content": parsed_content,
            "raw_content_json": json.dumps(parsed_content, ensure_ascii=False) if not isinstance(parsed_content, str) else json.dumps({"raw": parsed_content}),
            "author_display_name": row[5] or row[1] or "Kira Creator",
            "views_count": (row[6] or 0) + 1,
            "created_at": row[7],
            "excerpt": excerpt,
            "share_url": str(request.url),
        },
    )
