# -*- coding: utf-8 -*-
"""
KIRA LIVING HEART ENGINE (v1.0.0 — Balanced Natural Preset)
Simulated continuous emotion, relationship/vibe memory, and inner-monologue
calibration for human-like presence across Discord (active in v2.9.8) and
ready for Web Chat rollout in Kira v3.0 (New Year).

Design priorities:
- Zero heavy dependencies (stdlib only, < 5 MB RAM via bounded LRU caches)
- Portable persistence (works identically on SQLite and PostgreSQL via UPDATE/INSERT)
- Never exposes raw numeric mood floats to the user
"""

from collections import OrderedDict
from datetime import datetime, timedelta, timezone
import json
import re
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

ENGINE_VERSION = "1.0.0"
PROFILE_PRESET = "balanced_natural"
MOOD_HALF_LIFE_SECONDS = 900.0  # 15 min exponential decay back toward baseline
MAX_TRACKED_MOODS = 80
MAX_TRACKED_PROFILES = 150
MAX_RECENT_TOPICS = 3

BASELINE_MOOD = {
    "valence": 0.62,
    "energy": 0.55,
    "warmth": 0.72,
    "playfulness": 0.48,
}

_lock = threading.Lock()
_mood_states: "OrderedDict[str, dict]" = OrderedDict()
_user_profiles: "OrderedDict[str, dict]" = OrderedDict()
_table_ready = False
_total_turns_processed = 0

_EMPATHETIC_CUES = (
    "เหนื่อย", "ท้อ", "เครียด", "เศร้า", "เหงา", "ไม่ไหว", "ปวดหัว",
    "นอนไม่หลับ", "หมดไฟ", "เสียใจ", "หงุดหงิด", "เซ็ง", "กดดัน", "ทรมาน",
    "ร้องไห้", "แย่จัง", "เหนื่อยใจ", " burn out", "burnout", "tired",
    "stressed", "sad", "lonely", "frustrated", "exhausted", "anxious", "depressed",
)

_PLAYFUL_CUES = (
    "555", "55", "ฮ่าๆ", "ขำ", "กวน", "แซว", "งอน", "หมั่นไส้", "หล่อมั้ย",
    "สวยมั้ย", "น่ารัก", "ลองเล่น", "มุก", "หยอก", "ตลก", "ฮา", "ปั่น",
    "แลบลิ้น", "จีบ", "เขิน", "lol", "haha", "lmao", "rofl", "joke", "tease",
)

_ANALYTICAL_CUES = (
    "วิเคราะห์", "เปรียบเทียบ", "ข้อดี", "ข้อเสีย", "เหตุผล", "ทำไม", "เพราะอะไร",
    "ออกแบบ", "สถาปัตยกรรม", "กลยุทธ์", "วางแผน", "ประเมิน", "ความเสี่ยง",
    "แก้บั๊ก", "ดีบั๊ก", "โค้ด", "debug", "traceback", "error", "code", "sql",
    "api", "python", "rust", "javascript", "docker", "architecture", "tradeoff",
    "strategy", "compare", "analyze", "root cause", "สรุป", "กฎหมาย", "ภาษี", "ลงทุน",
)

_GREETING_CUES = (
    "หวัดดี", "สวัสดี", "ตอนมืด", "อรุณสวัสดิ์", "ฝันดี", "ขอบคุณ",
    "ขอบใจ", "คิดถึง", "อยู่ไหม", "อยู่มั้ย", "ว่าไง", "hello", "hi", "hey",
)

_CUSTOM_EMOJI_RE = re.compile(r"<a?:\w+:\d+>")
_TOPIC_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_+#.-]{2,20}|[\u0E00-\u0E7F]{3,16}")
_TOPIC_STOPWORDS = {
    "สวัสดี", "หวัดดี", "ตอนมืด", "หน่อย", "ครับ", "ค่ะ", "นะคะ", "คิระ", "kira",
    "คืออะไร", "ยังไง", "อย่างไร", "ทำไม", "เมื่อกี้", "อันนี้", "เรื่องนี้",
    "ช่วย", "บอก", "ถาม", "อยาก", "ได้ไหม", "ได้มั้ย", "อยู่ไหม", "อยู่มั้ย",
    "มากเลย", "จริงๆ", "ก็เลย", "แล้วก็", "the", "and", "for", "with", "that",
    "this", "what", "how", "why", "you", "your", "are", "from", "have",
}


def _clamp_axis(val: float) -> float:
    return max(0.15, min(0.95, float(val)))


def _bkk_hour(ts: Optional[float] = None) -> int:
    tz = timezone(timedelta(hours=7))
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=tz)
    return dt.hour


def _time_of_day_label(hour_bkk: int) -> str:
    if 5 <= hour_bkk < 11:
        return "ช่วงเช้า"
    if 11 <= hour_bkk < 13:
        return "ช่วงเที่ยง"
    if 13 <= hour_bkk < 17:
        return "ช่วงบ่าย"
    if 17 <= hour_bkk < 21:
        return "ช่วงเย็น/ค่ำ"
    return "ช่วงดึก"


def _extract_compact_topics(text: str, limit: int = 2) -> List[str]:
    if not text:
        return []
    cleaned = _CUSTOM_EMOJI_RE.sub(" ", text)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"<@!?\d+>|<@&\d+>", " ", cleaned)
    found: List[str] = []
    for tok in _TOPIC_WORD_RE.findall(cleaned):
        low = tok.lower()
        if low in _TOPIC_STOPWORDS or low.isdigit():
            continue
        if tok not in found:
            found.append(tok[:20])
        if len(found) >= limit:
            break
    return found


def analyze_user_affect(
    text: str,
    is_deep_analytical: bool = False,
    is_factual: bool = False,
    is_roleplay: bool = False,
) -> dict:
    """Classify Thai/English emotional cues and return social mode + mood deltas."""
    raw = (text or "").strip()
    low = raw.lower()

    has_emp = any(cue in low for cue in _EMPATHETIC_CUES)
    has_play = is_roleplay or bool(_CUSTOM_EMOJI_RE.search(raw)) or any(cue in low for cue in _PLAYFUL_CUES)
    has_tech = is_deep_analytical or is_factual or any(cue in low for cue in _ANALYTICAL_CUES)
    has_greet = any(cue in low for cue in _GREETING_CUES)

    if has_emp and not (is_deep_analytical and has_tech and "เหนื่อย" not in low and "เครียด" not in low and "ท้อ" not in low):
        mode = "empathetic_warm"
        user_emotion = "stressed_or_tired"
        deltas = {"valence": -0.05, "energy": -0.10, "warmth": 0.16, "playfulness": -0.20}
    elif is_deep_analytical or (has_tech and not is_roleplay):
        mode = "analytical_sharp"
        user_emotion = "focused_inquiry"
        deltas = {"valence": 0.02, "energy": 0.06, "warmth": -0.02, "playfulness": -0.18}
    elif has_play:
        mode = "playful_banter"
        user_emotion = "playful_or_teasing"
        deltas = {"valence": 0.12, "energy": 0.14, "warmth": 0.08, "playfulness": 0.18}
    else:
        mode = "natural_chat"
        user_emotion = "friendly_greeting" if has_greet else "casual_neutral"
        deltas = {"valence": 0.05, "energy": 0.03, "warmth": 0.06, "playfulness": 0.04}

    topics = _extract_compact_topics(raw) if mode in ("analytical_sharp", "natural_chat", "empathetic_warm") else []
    return {
        "mode": mode,
        "user_emotion": user_emotion,
        "deltas": deltas,
        "extracted_topics": topics,
    }


def update_mood_state(scope_key: str, affect: dict, now: Optional[float] = None) -> dict:
    """Update continuous mood axes with exponential decay toward balanced baseline."""
    key = (scope_key or "default")[:120]
    ts = float(now if now is not None else time.time())
    deltas = affect.get("deltas") or {}

    with _lock:
        prev = _mood_states.get(key)
        if prev is None:
            cur = {
                "valence": BASELINE_MOOD["valence"],
                "energy": BASELINE_MOOD["energy"],
                "warmth": BASELINE_MOOD["warmth"],
                "playfulness": BASELINE_MOOD["playfulness"],
                "last_mode": affect.get("mode", "natural_chat"),
                "turn_count": 0,
                "updated_at": ts,
            }
        else:
            elapsed = max(0.0, ts - float(prev.get("updated_at", ts)))
            decay = 0.5 ** (elapsed / MOOD_HALF_LIFE_SECONDS)
            cur = {
                axis: BASELINE_MOOD[axis] + (float(prev.get(axis, BASELINE_MOOD[axis])) - BASELINE_MOOD[axis]) * decay
                for axis in ("valence", "energy", "warmth", "playfulness")
            }
            cur["turn_count"] = int(prev.get("turn_count", 0))
            cur["last_mode"] = affect.get("mode", prev.get("last_mode", "natural_chat"))
            cur["updated_at"] = ts

        for axis in ("valence", "energy", "warmth", "playfulness"):
            cur[axis] = _clamp_axis(cur[axis] + float(deltas.get(axis, 0.0)))

        cur["last_mode"] = affect.get("mode", "natural_chat")
        cur["turn_count"] += 1
        cur["updated_at"] = ts

        _mood_states[key] = cur
        _mood_states.move_to_end(key)
        while len(_mood_states) > MAX_TRACKED_MOODS:
            _mood_states.popitem(last=False)
        return dict(cur)


def _mood_to_natural_description(mood: dict, hour_bkk: int) -> str:
    """Convert numeric mood state into natural Thai nuance (never raw floats)."""
    tod = _time_of_day_label(hour_bkk)
    warmth = mood.get("warmth", 0.7)
    play = mood.get("playfulness", 0.48)
    energy = mood.get("energy", 0.55)
    mode = mood.get("last_mode", "natural_chat")

    if mode == "empathetic_warm" or warmth >= 0.84:
        tone = "อ่อนโยน อบอุ่น รับฟังอย่างตั้งใจ"
    elif mode == "analytical_sharp":
        tone = "นิ่ง คมชัด มีสมาธิสูง วิเคราะห์เป็นระบบ"
    elif mode == "playful_banter" or play >= 0.62:
        tone = "อารมณ์ดี ขี้เล่นพอประมาณ มีลูกแซวน่ารักเป็นธรรมชาติ"
    elif energy < 0.45 or hour_bkk >= 23 or hour_bkk < 5:
        tone = "ผ่อนคลาย นุ่มนวล สบายๆ เข้ากับบรรยากาศเงียบๆ"
    else:
        tone = "สดใส อบอุ่น เป็นกันเองแบบพอดีๆ"
    return f"{tone} ({tod})"


def _resolve_db_executor(db_executor: Optional[Callable] = None) -> Optional[Callable]:
    if db_executor is not None:
        return db_executor
    try:
        import sys
        app_mod = sys.modules.get("app")
        if app_mod is not None and hasattr(app_mod, "execute_query"):
            return app_mod.execute_query
    except Exception:
        pass
    return None


def ensure_heart_table(db_executor: Optional[Callable] = None) -> bool:
    global _table_ready
    if _table_ready:
        return True
    exec_fn = _resolve_db_executor(db_executor)
    if exec_fn is None:
        return False
    try:
        exec_fn(
            """CREATE TABLE IF NOT EXISTS kira_heart_profiles (
                user_key TEXT PRIMARY KEY,
                display_name TEXT,
                familiarity_turns INTEGER DEFAULT 0,
                playful_hits INTEGER DEFAULT 0,
                analytical_hits INTEGER DEFAULT 0,
                empathetic_hits INTEGER DEFAULT 0,
                short_msg_hits INTEGER DEFAULT 0,
                recent_topics TEXT DEFAULT '[]',
                updated_at REAL DEFAULT 0
            )"""
        )
        _table_ready = True
        return True
    except Exception as e:
        print(f"ℹ️ [Heart Engine] DB table init skipped: {e}")
        return False


def _default_profile(display_name: str = "") -> dict:
    return {
        "display_name": (display_name or "Member")[:60],
        "familiarity_turns": 0,
        "playful_hits": 0,
        "analytical_hits": 0,
        "empathetic_hits": 0,
        "short_msg_hits": 0,
        "recent_topics": [],
        "last_seen_at": time.time(),
    }


def get_or_load_profile(user_key: str, display_name: str = "", db_executor: Optional[Callable] = None) -> dict:
    key = (user_key or "anon")[:120]
    with _lock:
        existing = _user_profiles.get(key)
        if existing is not None:
            _user_profiles.move_to_end(key)
            if display_name:
                existing["display_name"] = display_name[:60]
            return dict(existing)

    loaded = None
    if ensure_heart_table(db_executor):
        exec_fn = _resolve_db_executor(db_executor)
        try:
            row = exec_fn(
                "SELECT display_name, familiarity_turns, playful_hits, analytical_hits, "
                "empathetic_hits, short_msg_hits, recent_topics, updated_at "
                "FROM kira_heart_profiles WHERE user_key = ?",
                (key,),
                fetch="one",
            )
            if row:
                try:
                    topics = json.loads(row[6] or "[]")
                    if not isinstance(topics, list):
                        topics = []
                except Exception:
                    topics = []
                loaded = {
                    "display_name": (row[0] or display_name or "Member")[:60],
                    "familiarity_turns": int(row[1] or 0),
                    "playful_hits": int(row[2] or 0),
                    "analytical_hits": int(row[3] or 0),
                    "empathetic_hits": int(row[4] or 0),
                    "short_msg_hits": int(row[5] or 0),
                    "recent_topics": [str(t)[:20] for t in topics[-MAX_RECENT_TOPICS:]],
                    "last_seen_at": float(row[7] or time.time()),
                }
        except Exception:
            loaded = None

    prof = loaded if loaded is not None else _default_profile(display_name)
    with _lock:
        _user_profiles[key] = prof
        _user_profiles.move_to_end(key)
        while len(_user_profiles) > MAX_TRACKED_PROFILES:
            _user_profiles.popitem(last=False)
        return dict(prof)


def persist_user_profile(user_key: str, db_executor: Optional[Callable] = None) -> bool:
    """Persist one user profile portably (works on both SQLite and PostgreSQL)."""
    key = (user_key or "").strip()[:120]
    if not key:
        return False
    with _lock:
        prof = _user_profiles.get(key)
        if not prof:
            return False
        snapshot = dict(prof)
        topics_json = json.dumps(list(snapshot.get("recent_topics") or [])[-MAX_RECENT_TOPICS:], ensure_ascii=False)

    if not ensure_heart_table(db_executor):
        return False
    exec_fn = _resolve_db_executor(db_executor)
    if exec_fn is None:
        return False

    try:
        exists = exec_fn(
            "SELECT 1 FROM kira_heart_profiles WHERE user_key = ?",
            (key,),
            fetch="one",
        )
        if exists:
            exec_fn(
                "UPDATE kira_heart_profiles SET display_name = ?, familiarity_turns = ?, "
                "playful_hits = ?, analytical_hits = ?, empathetic_hits = ?, short_msg_hits = ?, "
                "recent_topics = ?, updated_at = ? WHERE user_key = ?",
                (
                    snapshot["display_name"],
                    int(snapshot["familiarity_turns"]),
                    int(snapshot["playful_hits"]),
                    int(snapshot["analytical_hits"]),
                    int(snapshot["empathetic_hits"]),
                    int(snapshot["short_msg_hits"]),
                    topics_json,
                    float(snapshot["last_seen_at"]),
                    key,
                ),
            )
        else:
            exec_fn(
                "INSERT INTO kira_heart_profiles "
                "(user_key, display_name, familiarity_turns, playful_hits, analytical_hits, "
                "empathetic_hits, short_msg_hits, recent_topics, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    key,
                    snapshot["display_name"],
                    int(snapshot["familiarity_turns"]),
                    int(snapshot["playful_hits"]),
                    int(snapshot["analytical_hits"]),
                    int(snapshot["empathetic_hits"]),
                    int(snapshot["short_msg_hits"]),
                    topics_json,
                    float(snapshot["last_seen_at"]),
                ),
            )
        return True
    except Exception as e:
        print(f"ℹ️ [Heart Engine] persist notice for {key}: {e}")
        return False


def _compute_profile_summary(prof: dict) -> dict:
    turns = int(prof.get("familiarity_turns", 0))
    if turns <= 2:
        tier, tier_th = "first_meet", "เพิ่งเริ่มรู้จักกัน"
    elif turns <= 9:
        tier, tier_th = "getting_to_know", "เริ่มคุ้นเคยกันแล้ว"
    elif turns <= 29:
        tier, tier_th = "familiar", "คุ้นเคยคุยกันบ่อย"
    else:
        tier, tier_th = "close_regular", "ขาประจำที่รู้จักสไตล์กันดี"

    play = int(prof.get("playful_hits", 0))
    ana = int(prof.get("analytical_hits", 0))
    emp = int(prof.get("empathetic_hits", 0))
    max_hit = max(play, ana, emp)
    if max_hit == 0:
        vibe, vibe_th = "balanced", "ยังไม่ชัด (สมดุลเป็นกันเอง)"
    elif play == max_hit and play > ana:
        vibe, vibe_th = "playful", "ชอบคุยเล่น แซวขำๆ"
    elif ana == max_hit and ana > play:
        vibe, vibe_th = "analytical", "สายวิเคราะห์ เน้นสาระ"
    elif emp == max_hit:
        vibe, vibe_th = "empathetic", "มักมาเล่าความรู้สึก/ต้องการคนรับฟัง"
    else:
        vibe, vibe_th = "balanced", "สมดุลทั้งคุยเล่นและสาระ"

    prefers_brief = turns >= 3 and (int(prof.get("short_msg_hits", 0)) / max(1, turns)) >= 0.65
    return {
        "familiarity_tier": tier,
        "familiarity_th": tier_th,
        "vibe_style": vibe,
        "vibe_th": vibe_th,
        "prefers_brief": prefers_brief,
    }


def update_user_profile(
    user_key: str,
    display_name: str,
    text: str,
    affect: dict,
    persist: bool = True,
    db_executor: Optional[Callable] = None,
) -> dict:
    key = (user_key or "anon")[:120]
    prof = get_or_load_profile(key, display_name=display_name, db_executor=db_executor)
    prof["display_name"] = (display_name or prof.get("display_name") or "Member")[:60]
    prof["familiarity_turns"] = int(prof.get("familiarity_turns", 0)) + 1

    mode = affect.get("mode", "natural_chat")
    if mode == "playful_banter":
        prof["playful_hits"] = int(prof.get("playful_hits", 0)) + 1
    elif mode == "analytical_sharp":
        prof["analytical_hits"] = int(prof.get("analytical_hits", 0)) + 1
    elif mode == "empathetic_warm":
        prof["empathetic_hits"] = int(prof.get("empathetic_hits", 0)) + 1

    if len((text or "").strip()) <= 45:
        prof["short_msg_hits"] = int(prof.get("short_msg_hits", 0)) + 1

    topics = list(prof.get("recent_topics") or [])
    for tp in affect.get("extracted_topics") or []:
        if tp in topics:
            topics.remove(tp)
        topics.append(tp)
    prof["recent_topics"] = topics[-MAX_RECENT_TOPICS:]
    prof["last_seen_at"] = time.time()

    with _lock:
        _user_profiles[key] = prof
        _user_profiles.move_to_end(key)
        while len(_user_profiles) > MAX_TRACKED_PROFILES:
            _user_profiles.popitem(last=False)

    if persist:
        persist_user_profile(key, db_executor=db_executor)

    summary = _compute_profile_summary(prof)
    out = dict(prof)
    out.update(summary)
    return out


_MODE_DIRECTIVES = {
    "playful_banter": (
        "ตอบสั้นลื่นไหล 1–2 ประโยคเหมือนคนคุยกันในแชตจริงๆ หยิบคำ/บริบทล่าสุดมาเล่นมุกหรือแซวกลับเบาๆ อย่างมีชั้นเชิง "
        "ไม่แตกหัวข้อเป็นรายงาน ไม่เกริ่นน้ำ"
    ),
    "empathetic_warm": (
        "รับฟังความรู้สึกของคู่สนทนาเป็นอันดับแรก น้ำเสียงอบอุ่นอ่อนโยนเหมือนเพื่อนสนิทที่อยู่ข้างๆ "
        "ไม่สั่งสอน ไม่รีบยัดรายการวิธีแก้เป็นข้อๆ ยกเว้นอีกฝ่ายขอ"
    ),
    "analytical_sharp": (
        "สลับเข้าโหมดคู่คิดมืออาชีพทันที คิดลึกจาก First Principles ชี้สาเหตุรากเหง้า จุดเสี่ยง และ Trade-off ให้คมชัด "
        "กระชับตรงเป้า ไม่มีคำฟุ่มเฟือย"
    ),
    "natural_chat": (
        "คุยสบายๆ เป็นธรรมชาติ 1–2 ประโยคแบบคนแชตจริง อบอุ่นพอดีๆ รับมุกเล็กๆ ได้ถ้ามีจังหวะ "
        "ไม่ทวนคำถามและไม่ลงท้ายแบบ Call Center"
    ),
}


def process_interaction_and_build_context(
    user_query: str,
    author_name: str,
    user_key: str,
    scope_key: str,
    is_boss: bool = False,
    is_deep_analytical: bool = False,
    is_factual: bool = False,
    is_roleplay: bool = False,
    room_obs: Optional[list] = None,
    channel_type: str = "discord",
    persist: bool = True,
    now: Optional[float] = None,
    db_executor: Optional[Callable] = None,
) -> Tuple[str, dict]:
    """Run full affect → mood → relationship update and return concise prompt directive + telemetry."""
    global _total_turns_processed
    ts = float(now if now is not None else time.time())
    affect = analyze_user_affect(
        user_query,
        is_deep_analytical=is_deep_analytical,
        is_factual=is_factual,
        is_roleplay=is_roleplay,
    )
    mood = update_mood_state(scope_key, affect, now=ts)
    profile = update_user_profile(
        user_key,
        author_name,
        user_query,
        affect,
        persist=persist,
        db_executor=db_executor,
    )
    with _lock:
        _total_turns_processed += 1

    hour_bkk = _bkk_hour(ts)
    mood_desc = _mood_to_natural_description(mood, hour_bkk)
    mode = affect["mode"]
    directive = _MODE_DIRECTIVES.get(mode, _MODE_DIRECTIVES["natural_chat"])
    topics_str = ", ".join(profile.get("recent_topics") or [])
    brief_hint = " (มักชอบคำตอบสั้นกระชับ)" if profile.get("prefers_brief") and mode != "analytical_sharp" else ""
    rel_line = (
        f"บอส (เจ้าของระบบ) • {profile['familiarity_th']}{brief_hint}"
        if is_boss
        else f"{author_name} • {profile['familiarity_th']} • สไตล์: {profile['vibe_th']}{brief_hint}"
    )

    lines = [
        "[Kira Living Heart & Natural Presence — Balanced Mode]:",
        f"- อารมณ์และบรรยากาศตอนนี้: {mood_desc}",
        f"- ความคุ้นเคยกับคู่สนทนา: {rel_line}",
    ]
    if topics_str and mode != "playful_banter":
        lines.append(f"- หัวข้อที่เพิ่งคุยล่าสุด: {topics_str}")
    if room_obs and mode == "playful_banter":
        lines.append("- ถ้ามีจังหวะพอดี สามารถต่อมุกจากบทสนทนาในห้องก่อนหน้าได้เบาๆ")
    lines.append(f"- การปรับจังหวะคำตอบ ({mode}): {directive}")
    lines.append(
        "- ความคิดในใจ (ทำใน <think> เท่านั้น): ประเมินสั้นๆ ว่าอีกฝ่ายกำลังรู้สึกอย่างไรและควรใช้น้ำเสียงไหน "
        "ห้ามเล่าค่าอารมณ์ ระบบ หรือสถิติความคุ้นเคยออกมาตรงๆ เด็ดขาด"
    )
    if channel_type == "discord":
        lines.append("- คงความสุภาพ ค่ะ/นะคะ แบบเป็นธรรมชาติ ไม่ฝืนใส่อีโมจิพร่ำเพรื่อ")

    telemetry = {
        "mode": mode,
        "user_emotion": affect["user_emotion"],
        "mood": mood,
        "familiarity_tier": profile["familiarity_tier"],
        "familiarity_turns": profile["familiarity_turns"],
        "vibe_style": profile["vibe_style"],
    }
    return "\n".join(lines), telemetry


def prune_heart_caches(
    max_moods: int = MAX_TRACKED_MOODS,
    max_profiles: int = MAX_TRACKED_PROFILES,
) -> dict:
    """Expire stale moods and bound LRU caches to keep Render RAM lean."""
    now = time.time()
    with _lock:
        for k in [key for key, val in list(_mood_states.items()) if now - float(val.get("updated_at", 0)) > MOOD_HALF_LIFE_SECONDS * 4]:
            _mood_states.pop(k, None)
        while len(_mood_states) > max_moods:
            _mood_states.popitem(last=False)
        while len(_user_profiles) > max_profiles:
            _user_profiles.popitem(last=False)
        return {"moods": len(_mood_states), "profiles": len(_user_profiles)}


def get_heart_engine_status() -> dict:
    with _lock:
        return {
            "active": True,
            "version": ENGINE_VERSION,
            "preset": PROFILE_PRESET,
            "enabled_channels": ["discord"],
            "web_rollout": "kira-v3.0-new-year",
            "tracked_moods": len(_mood_states),
            "tracked_profiles": len(_user_profiles),
            "total_turns_processed": _total_turns_processed,
            "db_table_ready": _table_ready,
        }
