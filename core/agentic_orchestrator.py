# -*- coding: utf-8 -*-
"""
KIRA HYPER-AGENTIC ENGINE (v1.0.0 — Plan -> Parallel Gather -> Execute -> Verify/Repair)

Antigravity-inspired disciplined agentic orchestrator fused with Kira AI's multi-channel
and Living Heart superpowers. Designed for zero heavy dependencies (stdlib only, < 1 MB RAM)
so Render's 512 MB instance stays lean and fast.
"""

from __future__ import annotations

import ast
import asyncio
from dataclasses import dataclass, field
import json
import re
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

ENGINE_VERSION = "1.0.0"
ARCHITECTURE_NAME = "plan-parallel-execute-verify"
CAPABILITIES = [
    "adaptive_plan_execute",
    "parallel_evidence_fanout",
    "multi_url_concurrent_scrape",
    "ast_json_mermaid_verifier",
    "cross_model_self_repair",
    "heart_emotion_fusion",
]

_lock = threading.Lock()
_stats = {
    "total_turns": 0,
    "fast_direct_turns": 0,
    "agentic_turns": 0,
    "parallel_evidence_gatherings": 0,
    "verified_deliverables": 0,
    "auto_repaired_deliverables": 0,
    "deterministic_fixes_applied": 0,
}

# --- Intent & Triage Patterns ---
_CODE_CUES = (
    "code", "python", "rust", "javascript", "typescript", "sql", "html", "css",
    "fastapi", "flask", "react", "node", "api", "bug", "error", "traceback",
    "exception", "syntax", "refactor", "algorithm", "function", "class ", "script",
    "regex", "docker", "kubernetes", "git",
    "โค้ด", "เขียนโปรแกรม", "เขียนโค้ด", "เขียนสคริปต์", "แก้บั๊ก", "ดีบั๊ก",
    "ฟังก์ชัน", "อัลกอริทึม", "สถาปัตยกรรม", "ออกแบบระบบ", "สคริปต์", "ฐานข้อมูล",
    "คำสั่ง sql", "หน้าเว็บ", "บัก", "บั๊ก",
)

_ANALYTICAL_CUES = (
    "วิเคราะห์", "เปรียบเทียบ", "ข้อดี", "ข้อเสีย", "วางแผน", "กลยุทธ์", "สรุป",
    "คำนวณ", "พิสูจน์", "อธิบายละเอียด", "เจาะลึก", "แผนงาน", "ขั้นตอน", "แนวทาง",
    "ความเสี่ยง", "ประเมิน", "ผังงาน", "กราฟ", "แผนภาพ", "ไดอะแกรม",
    "compare", "analyze", "analysis", "strategy", "roadmap", "tradeoff",
    "trade-off", "architecture", "benchmark", "calculate", "prove", "derive",
    "mermaid", "flowchart", "diagram", "chart", "spec", "blueprint", "plan",
    "evaluate", "root cause", "debug", "optimize",
)

_WEATHER_CUES = ("สภาพอากาศ", "พยากรณ์อากาศ", "อุณหภูมิ", "ฝนจะตก", "ฝนตกไหม")
_URL_RE = re.compile(r"(https?://[^\s<>\"')\]]+)")
_LIST_ITEM_RE = re.compile(r"(?:^|\n)\s*(?:\d+[\.\)]|[-*•])\s+([^\n]+)")
_FENCE_BLOCK_RE = re.compile(r"```([a-zA-Z0-9_+-]*)[ \t]*\r?\n([\s\S]*?)```")
_VALID_MERMAID_HEADERS = (
    "flowchart", "graph", "sequencediagram", "statediagram", "statediagram-v2",
    "classdiagram", "erdiagram", "xychart-beta", "mindmap", "pie", "gantt",
    "timeline", "journey", "gitgraph", "quadrantchart", "c4context",
)

_STEP_LABELS = {
    "th": {
        "plan": "วิเคราะห์และแตกแผนปฏิบัติการ",
        "gather": "รวบรวมหลักฐานคู่ขนาน",
        "execute": "สังเคราะห์คำตอบและชิ้นงาน",
        "verify": "ตรวจสอบความถูกต้อง (Verification Gate)",
    },
    "en": {
        "plan": "Plan & Decompose Goals",
        "gather": "Parallel Evidence Fan-Out",
        "execute": "Synthesize Deliverable",
        "verify": "Verify & Self-Repair Gate",
    },
    "zh": {
        "plan": "分析并拆解执行计划",
        "gather": "并行收集证据与资料",
        "execute": "综合生成答案与交付物",
        "verify": "确定性验证与自我修复",
    },
    "ko": {
        "plan": "분석 및 실행 계획 수립",
        "gather": "병렬 근거 수집",
        "execute": "결과물 종합 생성",
        "verify": "검증 및 자동 복구 게이트",
    },
    "ja": {
        "plan": "分析と実行計画の分解",
        "gather": "並列エビデンス収集",
        "execute": "成果物と回答の合成",
        "verify": "検証・自動修復ゲート",
    },
}

_REQUEST_CODE_CUES = (
    "เขียนโค้ด", "เขียนโปรแกรม", "เขียนสคริปต์", "เขียนฟังก์ชัน", "สร้างฟังก์ชัน",
    "write code", "write a python", "write a script", "write a function",
    "implement in python", "give me python", "python code", "javascript code",
    "html code", "sql query", "เขียน sql", "ขอโค้ด",
)

_EXPLICIT_PY_CUES = (
    "python", "ไพทอน", ".py",
)

_EXPLICIT_JSON_CUES = (
    "json", "กราฟ", "chart",
)

_EXPLICIT_MERMAID_CUES = (
    "mermaid", "flowchart", "ผังงาน", "sequence diagram",
)


def extract_urls(text: str, max_urls: int = 3) -> List[str]:
    """Extract up to `max_urls` unique HTTP(S) URLs from text, trimming trailing punctuation."""
    if not text:
        return []
    seen = set()
    urls: List[str] = []
    for raw in _URL_RE.findall(text):
        cleaned = raw.rstrip(".,;:!?\"')")
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)
            if len(urls) >= max_urls:
                break
    return urls


def extract_sub_goals(user_input: str, max_goals: int = 4) -> List[str]:
    """Decompose multi-part prompts into concise explicit sub-goals."""
    text = (user_input or "").strip()
    if not text:
        return []

    goals: List[str] = []
    # 1. Explicit numbered / bulleted items (multiline OR inline on a single line)
    list_matches = [m.strip() for m in _LIST_ITEM_RE.findall(text) if len(m.strip()) >= 6]
    if len(list_matches) < 2:
        inline_matches = [
            m.strip()
            for m in re.findall(r"(?:^|\s)\d+[\.\)]\s*([^\n]+?)(?=(?:\s+\d+[\.\)]\s)|$)", text)
            if len(m.strip()) >= 6
        ]
        if len(inline_matches) >= 2:
            list_matches = inline_matches
    if len(list_matches) >= 2:
        for item in list_matches[:max_goals]:
            goals.append(item[:140])
        return goals

    # 2. Split on question marks or explicit Thai/English multi-task connectors
    parts: List[str] = []
    if text.count("?") >= 2 or text.count("？") >= 2:
        parts = [p.strip() for p in re.split(r"[?？]+", text) if len(p.strip()) >= 8]
    else:
        connector_split = re.split(
            r"(?:\n+|;\s+|\s+และช่วย|\s+พร้อมทั้ง|\s+รวมถึง|\s+แล้วก็|\s+and\s+also\s+|\s+plus\s+)",
            text,
            flags=re.IGNORECASE,
        )
        parts = [p.strip(" ,.-•") for p in connector_split if len(p.strip(" ,.-•")) >= 12]

    if len(parts) >= 2:
        for p in parts[:max_goals]:
            goals.append(p[:140])
        return goals

    return [text[:160]]


def classify_and_plan_turn(
    user_input: str,
    model_version: str = "",
    flavor: str = "",
    force_web_search: bool = False,
    has_image: bool = False,
    has_file: bool = False,
    ui_lang: str = "th",
) -> dict:
    """
    Adaptive Plan-Execute triage (< 0.2 ms, zero LLM cost).
    Returns fast_direct for casual turns and agentic_plan_execute for complex/tool turns.
    """
    text = (user_input or "").strip()
    low = text.lower()
    mv = (model_version or "").lower()
    fl = (flavor or "").lower()
    lang_key = ui_lang if ui_lang in _STEP_LABELS else "th"

    urls = extract_urls(text, max_urls=3)
    has_code = any(cue in low for cue in _CODE_CUES)
    has_analytical = any(cue in low for cue in _ANALYTICAL_CUES)
    has_weather = any(cue in low for cue in _WEATHER_CUES)
    sub_goals = extract_sub_goals(text, max_goals=4)
    is_multi_part = len(sub_goals) >= 2 or text.count("?") >= 2 or text.count("？") >= 2
    is_reasoning_tier = any(tag in mv for tag in ("flagship", "reasoning", "ultra", "pro")) or fl == "reasoning"

    reasons: List[str] = []
    if has_code:
        reasons.append("code_or_architecture")
    if has_analytical:
        reasons.append("analytical_or_structured")
    if is_multi_part:
        reasons.append("multi_part_goal")
    if force_web_search:
        reasons.append("web_research")
    if urls:
        reasons.append(f"multi_url({len(urls)})" if len(urls) > 1 else "url_analysis")
    if has_file:
        reasons.append("document_analysis")
    if has_image:
        reasons.append("vision_inspection")
    if has_weather:
        reasons.append("realtime_weather")
    if is_reasoning_tier and len(text) >= 45 and not reasons:
        reasons.append("deep_reasoning_tier")
    if len(text) >= 110 and not reasons and any(c in low for c in ("ช่วย", "ทำไม", "ยังไง", "อย่างไร", "how", "why", "what", "build", "create", "design")):
        reasons.append("substantive_task")

    # Decide mode
    if reasons or (len(text) >= 70 and (has_code or has_analytical or is_multi_part)):
        mode = "agentic_plan_execute"
        should_emit_steps = True
    else:
        mode = "fast_direct"
        should_emit_steps = False

    labels = _STEP_LABELS[lang_key]
    steps = [
        {"id": "plan", "label": labels["plan"], "status": "in_progress" if should_emit_steps else "done", "detail": ""},
        {"id": "gather", "label": labels["gather"], "status": "pending", "detail": ""},
        {"id": "execute", "label": labels["execute"], "status": "pending", "detail": ""},
        {"id": "verify", "label": labels["verify"], "status": "pending", "detail": ""},
    ]

    with _lock:
        _stats["total_turns"] += 1
        if mode == "agentic_plan_execute":
            _stats["agentic_turns"] += 1
        else:
            _stats["fast_direct_turns"] += 1

    return {
        "mode": mode,
        "should_emit_steps": should_emit_steps,
        "reasons": reasons,
        "sub_goals": sub_goals,
        "urls": urls,
        "has_code_intent": has_code,
        "has_weather": has_weather,
        "ui_lang": lang_key,
        "steps": steps,
        "badge": "",
        "verification": None,
        "created_at": time.time(),
    }


def update_step_status(plan_state: dict, step_id: str, status: str, detail: str = "") -> dict:
    """Mutate a step status ('pending' | 'in_progress' | 'done') and optional short detail."""
    if not plan_state or "steps" not in plan_state:
        return plan_state
    for step in plan_state["steps"]:
        if step.get("id") == step_id:
            step["status"] = status
            if detail:
                step["detail"] = str(detail)[:90]
            break
    return plan_state


def format_agent_steps_tag(plan_state: dict) -> str:
    """Serialize compact step checklist state for streaming to Web UI."""
    payload = {
        "mode": plan_state.get("mode", "fast_direct"),
        "badge": plan_state.get("badge", ""),
        "reasons": (plan_state.get("reasons") or [])[:3],
        "steps": [
            {
                "id": s.get("id", ""),
                "label": s.get("label", ""),
                "status": s.get("status", "pending"),
                "detail": s.get("detail", ""),
            }
            for s in (plan_state.get("steps") or [])
        ],
    }
    return f"[AGENT_STEPS_JSON]{json.dumps(payload, ensure_ascii=False)}[/AGENT_STEPS_JSON]"


def build_execution_blueprint_directive(plan: dict, ui_lang: str = "th") -> str:
    """Build concise Antigravity-grade execution blueprint for complex turns."""
    if not plan or plan.get("mode") != "agentic_plan_execute":
        return ""
    sub_goals = plan.get("sub_goals") or []
    lines = [
        "[Kira Hyper-Agentic Execution Blueprint — Antigravity Precision Protocol]:",
        "- Execute systematically so the deliverable is complete, accurate, and ready to use on the first pass.",
    ]
    if sub_goals:
        lines.append("- Sub-goals that MUST ALL be addressed completely:")
        for idx, sg in enumerate(sub_goals, start=1):
            lines.append(f"  {idx}. {sg}")
    lines.extend([
        "- Verification-Before-Delivery rules:",
        "  • Any Python code block MUST be syntactically valid (`ast.parse` clean) and runnable without missing imports/placeholders.",
        "  • Any JSON or ```chart``` block MUST be strict valid JSON (no trailing commas, no comments, double quotes only).",
        "  • Any ```mermaid``` diagram MUST start with a valid diagram header and quote node labels containing parentheses/brackets, e.g. `id[\"Label (Detail)\"]`.",
        "  • State concrete trade-offs, edge cases, and practical recommendations directly — zero fluff or meta-commentary about this blueprint.",
    ])
    if ui_lang == "th":
        lines.append("- ตอบเป็นภาษาไทยชัดเจน สุภาพ (หนู/คิระ ลงท้าย ค่ะ/นะคะ) ยกเว้นศัพท์เทคนิคและโค้ด")
    return "\n".join(lines)


@dataclass
class EvidenceBundle:
    web_dossier: str = ""
    web_sources: List[dict] = field(default_factory=list)
    scraped_urls: List[Tuple[str, str]] = field(default_factory=list)
    weather_ctx: str = ""
    sources_count: int = 0
    summary_badge: str = ""
    thinking_logs: List[str] = field(default_factory=list)


async def _run_with_timeout(func: Callable, *args, timeout: float = 12.0, default=None):
    try:
        return await asyncio.wait_for(asyncio.to_thread(func, *args), timeout=timeout)
    except Exception:
        return default


async def safe_async_thread(func: Callable, default, *args):
    """Run a sync callable in a worker thread, returning `default` on any exception."""
    try:
        return await asyncio.to_thread(func, *args)
    except Exception:
        return default


async def gather_parallel_turn_evidence(
    user_input: str,
    force_web_search: bool = False,
    deep_mode: bool = False,
    urls: Optional[List[str]] = None,
    decide_search_fn: Optional[Callable[[str], str]] = None,
    deep_search_fn: Optional[Callable[[str, bool], Tuple[str, List[dict]]]] = None,
    scrape_url_fn: Optional[Callable[[str], str]] = None,
    weather_fn: Optional[Callable[[str], str]] = None,
    max_urls: int = 3,
    per_task_timeout: float = 14.0,
) -> EvidenceBundle:
    """
    Concurrent Evidence Fan-Out via asyncio.gather:
    Runs web search decision + search, up to 3 URL scrapes in parallel, and weather lookup together!
    """
    bundle = EvidenceBundle()
    target_urls = (urls if urls is not None else extract_urls(user_input, max_urls=max_urls))[:max_urls]
    low = (user_input or "").lower()
    want_weather = bool(weather_fn and any(cue in low for cue in _WEATHER_CUES))

    async def _search_branch():
        if not deep_search_fn:
            return "", [], ""
        search_term = ""
        if force_web_search:
            search_term = user_input
        elif decide_search_fn:
            search_term = await _run_with_timeout(decide_search_fn, user_input, timeout=min(per_task_timeout, 8.0), default="") or ""
        if not search_term:
            return "", [], ""
        res = await _run_with_timeout(deep_search_fn, search_term, deep_mode, timeout=per_task_timeout, default=("", []))
        if isinstance(res, tuple) and len(res) == 2:
            return res[0] or "", res[1] or [], search_term
        return "", [], search_term

    async def _scrape_branch(url: str):
        if not scrape_url_fn:
            return url, ""
        text = await _run_with_timeout(scrape_url_fn, url, timeout=per_task_timeout, default="") or ""
        return url, text

    async def _weather_branch():
        if not want_weather or not weather_fn:
            return ""
        return await _run_with_timeout(weather_fn, user_input, timeout=min(per_task_timeout, 8.0), default="") or ""

    coros = [_search_branch(), _weather_branch()]
    coros.extend(_scrape_branch(u) for u in target_urls)

    has_external_work = bool(force_web_search or decide_search_fn or want_weather or target_urls)
    if has_external_work:
        with _lock:
            _stats["parallel_evidence_gatherings"] += 1

    results = await asyncio.gather(*coros, return_exceptions=True)

    # 1. Web search result
    search_res = results[0]
    if isinstance(search_res, tuple) and len(search_res) == 3:
        dossier_text, web_sources, q_used = search_res
        if dossier_text:
            bundle.web_dossier = dossier_text
        if web_sources:
            bundle.web_sources = web_sources
            domains = ", ".join([s.get("domain", "") for s in web_sources[:3] if s.get("domain")])
            bundle.thinking_logs.append(f"🌐 ค้นพบ {len(web_sources)} แหล่งข้อมูลสด ({domains}) จากการสืบค้นคู่ขนาน")
        elif q_used:
            bundle.thinking_logs.append(f"🌐 ตรวจสอบข้อมูลสดสำหรับ \"{q_used}\" เรียบร้อย")

    # 2. Weather result
    weather_res = results[1]
    if isinstance(weather_res, str) and weather_res.strip():
        bundle.weather_ctx = weather_res.strip()
        bundle.thinking_logs.append("🌦️ ดึงข้อมูลสภาพอากาศเรียลไทม์คู่ขนานเรียบร้อย")

    # 3. Multi-URL scrape results
    for url_res in results[2:]:
        if isinstance(url_res, tuple) and len(url_res) == 2:
            u, scraped = url_res
            if scraped and str(scraped).strip():
                bundle.scraped_urls.append((u, str(scraped).strip()))
    if bundle.scraped_urls:
        bundle.thinking_logs.append(f"🔗 อ่านเนื้อหา {len(bundle.scraped_urls)} เว็บไซต์พร้อมกันแบบคู่ขนานเรียบร้อย")

    bundle.sources_count = len(bundle.web_sources) + len(bundle.scraped_urls) + (1 if bundle.weather_ctx else 0)
    if bundle.scraped_urls and len(bundle.scraped_urls) > 1:
        bundle.summary_badge = f"{len(bundle.scraped_urls)} URLs Read"
    elif bundle.web_sources:
        bundle.summary_badge = f"{len(bundle.web_sources)} Live Sources"
    elif bundle.scraped_urls:
        bundle.summary_badge = "1 URL Read"
    elif bundle.weather_ctx:
        bundle.summary_badge = "Live Weather"
    return bundle


# --- Deterministic Auto-Fixes & Verification Gate ---

_MERMAID_NODE_PAREN_RE = re.compile(r'(\b[A-Za-z_][A-Za-z0-9_]*)\[([^"\[\]\n]*[\(\)][^"\[\]\n]*)\]')


def _fix_mermaid_block(mermaid_body: str) -> Tuple[str, bool]:
    changed = False

    def _repl(match: re.Match) -> str:
        nonlocal changed
        node_id, label = match.group(1), match.group(2).strip()
        # Avoid touching already-quoted labels or Mermaid special shapes
        if label.startswith('"') and label.endswith('"'):
            return match.group(0)
        safe_label = label.replace('"', "'")
        changed = True
        return f'{node_id}["{safe_label}"]'

    fixed = _MERMAID_NODE_PAREN_RE.sub(_repl, mermaid_body)
    return fixed, changed


def apply_deterministic_fixes(text: str) -> Tuple[str, List[str]]:
    """
    Apply zero-latency deterministic formatting fixes:
    1. Close an unclosed trailing triple-backtick fence (odd count).
    2. Quote unquoted Mermaid node labels containing parentheses to prevent render crashes.
    """
    if not text:
        return "", []
    fixed = text
    applied: List[str] = []

    # 1. Auto-close unclosed ``` code fence
    fence_count = len(re.findall(r"```", fixed))
    if fence_count % 2 == 1:
        fixed = fixed.rstrip() + "\n```"
        applied.append("auto_closed_code_fence")

    # 2. Quote Mermaid node labels containing parentheses
    mermaid_fixed_any = False

    def _mermaid_repl(match: re.Match) -> str:
        nonlocal mermaid_fixed_any
        lang = (match.group(1) or "").lower()
        body = match.group(2)
        if lang == "mermaid":
            new_body, chg = _fix_mermaid_block(body)
            if chg:
                mermaid_fixed_any = True
                return f"```{match.group(1)}\n{new_body}```"
        return match.group(0)

    fixed = _FENCE_BLOCK_RE.sub(_mermaid_repl, fixed)
    if mermaid_fixed_any:
        applied.append("quoted_mermaid_labels")

    if applied:
        with _lock:
            _stats["deterministic_fixes_applied"] += len(applied)
    return fixed, applied


def _clean_python_snippet_for_ast(code: str) -> str:
    """Strip shell magics (!pip / %magic / >>> prompt) before ast.parse validation."""
    lines = []
    for raw_line in code.splitlines():
        stripped = raw_line.lstrip()
        if stripped.startswith(("!pip", "!python", "!npm", "%", "$ ")):
            lines.append("")
            continue
        if stripped.startswith(">>> "):
            lines.append(stripped[4:])
        elif stripped.startswith("... "):
            lines.append(stripped[4:])
        else:
            lines.append(raw_line)
    return "\n".join(lines)


def verify_deliverable(text: str, user_input: str = "") -> dict:
    """
    Deterministic compiler/parser verification gate:
    - Python blocks -> ast.parse syntax check
    - JSON / Chart blocks -> json.loads validation
    - Mermaid blocks -> valid diagram declaration & balanced brackets/quotes
    - Explicit code-request check -> flags if user asked for code and 0 code blocks delivered
    """
    raw = text or ""
    checked = {"python": 0, "json": 0, "mermaid": 0}
    issues: List[str] = []

    blocks = _FENCE_BLOCK_RE.findall(raw)
    for lang_raw, body in blocks:
        lang = (lang_raw or "").strip().lower()
        code = body.strip()
        if not code:
            continue

        if lang in ("python", "py"):
            checked["python"] += 1
            cleaned_py = _clean_python_snippet_for_ast(code)
            if cleaned_py.strip():
                try:
                    ast.parse(cleaned_py)
                except SyntaxError as err:
                    issues.append(f"Python SyntaxError (line {err.lineno or '?'}): {err.msg}")

        elif lang in ("json", "chart"):
            checked["json"] += 1
            try:
                json.loads(code)
            except json.JSONDecodeError as err:
                issues.append(f"{lang.upper()} JSONDecodeError (line {err.lineno}, col {err.colno}): {err.msg}")

        elif lang == "mermaid":
            checked["mermaid"] += 1
            non_empty_lines = [
                ln.strip() for ln in code.splitlines()
                if ln.strip() and not ln.strip().startswith("%%")
            ]
            if not non_empty_lines:
                issues.append("Mermaid block is empty")
            else:
                first_tok = re.split(r"[\s{]+", non_empty_lines[0], maxsplit=1)[0].lower()
                if first_tok not in _VALID_MERMAID_HEADERS:
                    issues.append(f"Mermaid invalid header '{non_empty_lines[0][:40]}'")
                if code.count("[") != code.count("]"):
                    issues.append("Mermaid unbalanced square brackets '[' vs ']'")
                if code.count('"') % 2 == 1:
                    issues.append("Mermaid unbalanced double quotes '\"'")

    # Explicit code request completeness check
    low_q = (user_input or "").lower()
    asked_for_code = any(cue in low_q for cue in _REQUEST_CODE_CUES) or (
        any(cue in low_q for cue in _EXPLICIT_PY_CUES) and ("เขียน" in low_q or "write" in low_q or "create" in low_q or "สร้าง" in low_q)
    )
    if asked_for_code and not blocks and len(raw.strip()) >= 30:
        is_just_question = raw.strip().endswith(("?", "ไหมคะ", "มั้ยคะ", "หรือไม่คะ")) and len(raw.strip()) < 180
        if not is_just_question:
            issues.append("missing_code_deliverable: user explicitly requested code, but no fenced code block was delivered")

    passed = len(issues) == 0
    if passed:
        with _lock:
            _stats["verified_deliverables"] += 1

    # Pick crisp badge reflecting what was actually verified
    if not passed:
        badge = "Needs Repair"
    elif checked["python"] > 0 and checked["json"] > 0:
        badge = "AST & JSON Verified"
    elif checked["python"] > 0 and checked["mermaid"] > 0:
        badge = "AST & Mermaid Verified"
    elif checked["python"] > 0:
        badge = "Python AST Verified"
    elif checked["json"] > 0:
        badge = "JSON/Chart Verified"
    elif checked["mermaid"] > 0:
        badge = "Mermaid Verified"
    else:
        badge = "Verified"

    return {
        "passed": passed,
        "checked_blocks": checked,
        "issues": issues,
        "badge": badge,
    }


def record_auto_repair() -> None:
    with _lock:
        _stats["auto_repaired_deliverables"] += 1


def build_self_repair_prompts(
    user_input: str,
    sanitized_candidate: str,
    issues: List[str],
    ui_lang: str = "th",
) -> Tuple[str, str]:
    """Build (system_prompt, user_prompt) for the 1-pass cross-model self-repair critic."""
    issues_bullet = "\n".join(f"- {iss}" for iss in issues)
    lang_label = {
        "th": "Thai (ภาษาไทย สุภาพ หนู/คิระ ลงท้ายด้วย ค่ะ/นะคะ)",
        "en": "English",
        "zh": "Simplified Chinese",
        "ko": "Korean",
        "ja": "Japanese",
    }.get(ui_lang, "Thai (ภาษาไทย สุภาพ หนู/คิระ ลงท้ายด้วย ค่ะ/นะคะ)")
    sys_prompt = (
        f"You are Kira AI's Self-Repair Verification Critic. Respond in {lang_label}. "
        "Fix EVERY syntax, JSON, Mermaid, or missing-deliverable error listed below while preserving the full helpful answer. "
        "CRITICAL: Output ONLY the complete, repaired final answer. Do NOT mention internal checks or output <think> tags."
    )
    usr_prompt = (
        f"Original User Request:\n{(user_input or '')[:2000]}\n\n"
        f"Verification Failures Detected:\n{issues_bullet}\n\n"
        f"Draft Deliverable to Repair:\n{(sanitized_candidate or '')[:5000]}"
    )
    return sys_prompt, usr_prompt


def get_agentic_engine_status() -> dict:
    with _lock:
        return {
            "active": True,
            "version": ENGINE_VERSION,
            "architecture": ARCHITECTURE_NAME,
            "capabilities": list(CAPABILITIES),
            "metrics": dict(_stats),
        }
