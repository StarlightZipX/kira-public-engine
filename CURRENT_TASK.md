# 🧠 KIRA AI SYSTEM - CURRENT TASK & LIVING STATE ANCHOR

## 🚀 สถานะล่าสุด (Active Build: Kira v2.9.8 Production)
- **Active Version:** `v2.9.8` (`KIRA_SYSTEM_VERSION = "2.9.8"`, SW Cache `kira-ai-cache-v2.9.8-flagship`)
- **Production Endpoint:** `https://kira-public-engine.onrender.com` (Auto-Deploy ผ่าน `origin/main`)
- **กำหนดการ v3.0:** เตรียมปล่อย **Kira v3.0** ช่วง **ปีใหม่** ตามกำหนดการของบอส (คงสาย `v2.9.8` ไว้ในระหว่างนี้)

## ✅ งานระดับจุลภาคที่เพิ่งทำเสร็จสมบูรณ์ (รวมโมเดลเหลือสมองกลตัวท็อปหนึ่งเดียว — Kira 2.9 Flagship Core)
16. **Unified Single Flagship Brain & UI Polish (`app.py`, `core/agentic_orchestrator.py`, `templates/index.html`, `static/script.js`, `static/style.css`, `static/sw.js`, `test_agentic_orchestrator_suite.py`):**
   - **ถอด dropdown เลือกโมเดลทั้งหมดออก:** แทน `<select id="model-select">` (`Reasoning / Ultra / Pro / Flash / Vision / Boardroom`) ด้วย `<input type="hidden" id="model-select" value="2.9-flagship">` + ป้าย **`Kira 2.9`** เดี่ยวสะอาดตา, ซ่อนแถบ `Turbo / Reasoning / Studio` (`#sub-model-container`), แทน dropdown ใน Settings ด้วยป้าย `Kira 2.9 Flagship (อัตโนมัติ)`, และอัปเดต Onboarding Slide 2 (คง **Virtual Boardroom** ไว้ในเมนู `เครื่องมือ` ตามเดิม)
   - **Backend Unified Flagship (`2.9-flagship`):** `_route_brain()` และ `ChatRequest` / `user_preferences` ชี้ตรงไปที่ `PREFERRED_PRO` (`openai/gpt-oss-120b` — 120B Unified Super-Brain) พร้อม Auto Multimodal Vision เมื่อแนบภาพ, `_should_trigger_moa()` ตัดสินใจอัตโนมัติระหว่าง Fast Path (ทักทายสั้น) กับ Deep Reasoning (โจทย์ลึก/โค้ด/ยาว), และเปิด background Memory & Living Knowledge trigger สำหรับ `model_version != "boardroom"`
   - **เก็บงานจุดจุลภาค 2 จุดจากผลทดสอบสดรอบก่อน:** (1) เปลี่ยนไอคอน badge จาก `fa-shield-check` (FA Pro) เป็น `fa-shield-halved` (FA Free) เพื่อให้แสดงรูปโล่สีเขียวครบถ้วน และ (2) เสริม `extract_sub_goals()` ให้แยกข้อแบบ `1. ... 2. ...` บรรทัดเดียวกันได้แม่นยำ พร้อมอัปเกรด SW Cache เป็น `kira-ai-cache-v2.9.8-flagship` (`?v=20270102_v298_flagship`)
   - **การทดสอบ:** `node --check static/script.js` **ผ่าน**, `test_agentic_orchestrator_suite.py` **7/7**, `test_phase1_modular_suite.py` **5/5**, `test_heart_engine_suite.py` **5/5**, `test_subscription_suite.py` **11/11**, `test_discord_intelligence_suite.py` **ผ่านครบ**, `test_memory_hygiene_suite.py` **4/4**, `test_pwa_pdf_suite.py` **ผ่านครบ**, `test_settings_suite.py` **6/6**

## ✅ งานก่อนหน้าในสาย v2.9.8 (Kira Hyper-Agentic Engine v1.0 — Antigravity Core + Web Living Heart)
15. **Kira Hyper-Agentic Engine v1.0 (`core/agentic_orchestrator.py`, `app.py`, `discord_bot.py`, `kira_heart_engine.py`, `static/script.js`, `static/style.css`, `templates/index.html`, `static/sw.js`, `test_agentic_orchestrator_suite.py`):**
   - **Adaptive Plan-Execute Triage (`classify_and_plan_turn`):** แยกงานคุยทั่วไป (`fast_direct` < 0.2 ms, ไม่มี step clutter) ออกจากงานซับซ้อน/เขียนโค้ด/เปรียบเทียบ/Multi-URL/มีไฟล์ (`agentic_plan_execute`) พร้อมแตก `sub_goals` อัตโนมัติและส่ง Execution Blueprint
   - **Parallel Evidence & Memory Fan-Out (`asyncio.gather`):** ดึง RAG + Graph Memory + Living Knowledge พร้อมกันคู่ขนาน และรัน Web Search + Multi-URL Scraping (อ่านพร้อมกันสูงสุด **3 URLs!**) + Weather พร้อมกันแทนการรอทีละตัว
   - **Deterministic Verifier & 1-Pass Cross-Model Self-Repair Gate (`apply_deterministic_fixes`, `verify_deliverable`, `build_self_repair_prompts`):** ปิด code fence ที่ค้างและครอบ `""` ให้ label ของ Mermaid อัตโนมัติ, ตรวจ `ast.parse` ของ Python, `json.loads` ของ JSON/Chart, หัว/วงเล็บของ Mermaid, และตรวจจับกรณีผู้ใช้ขอโค้ดแต่ไม่ส่งโค้ด หากพบข้อผิดพลาดจะส่งซ่อมด้วย Critic 1 รอบก่อนส่งถึงผู้ใช้ (เชื่อมทั้ง Web `/api/chat` และ Discord Stage-2 Reviewer)
   - **Web + Discord Living Heart Fusion & Live Step Checklist UI:** เปิดใช้งาน `kira_heart_engine` ครบทั้ง `["discord", "web"]`, เพิ่มการ์ด `.kira-agentic-steps-card` (`[AGENT_STEPS_JSON]`) ที่แสดงความคืบหน้าสด `Plan → Parallel Gather → Synthesize → Verify` และยุบเป็น badge สรุป (`Python AST Verified` / `Self-Repaired & Verified`) เมื่อตอบจบ, รายงาน `agentic_engine` ใน `/api/health`, และอัปเกรด SW Cache เป็น `kira-ai-cache-v2.9.8-agentic` (`?v=20270102_v298_agentic`)
   - **การทดสอบ:** `test_agentic_orchestrator_suite.py` **6/6**, `test_phase1_modular_suite.py` **5/5** (`app.py` คุม < 10,200 บรรทัด), `test_heart_engine_suite.py` **5/5**, `test_subscription_suite.py` **11/11**, `test_discord_intelligence_suite.py` **ผ่านครบ**, `test_memory_hygiene_suite.py` **4/4**, `test_pwa_pdf_suite.py` **ผ่านครบ**, `test_line_webhook.py` **ผ่านครบ**, `node --check static/script.js` **ผ่าน**

## ✅ งานก่อนหน้าในสาย v2.9.8 (อัปเกรดสิทธิ์ทดลองใช้ฟรีเป็น 1 เดือน / 30 วัน • ฿0)
14. **Free Trial 1 เดือน (30 วัน • ฿0 • เปิดใช้ทันทีในคลิกเดียว จำกัด 1 บัญชี / 1 ครั้ง) (`app.py`, `routers/billing.py`, `routers/line_oa.py`, `templates/index.html`, `static/script.js`, `static/sw.js`, `test_subscription_suite.py`, `test_line_webhook.py`):**
   - **Plan Schema & DB Migration:** เปลี่ยน `SUBSCRIPTION_PLANS["trial"]` จาก `Starter Pass (฿39 / 7 วัน)` เป็น **`Free Trial (1 เดือน)` (`฿0 / 30 วัน`, โควตา 100 ข้อความ/วัน + Virtual Boardroom 3 ครั้ง/วัน)**, เพิ่มคอลัมน์ `trial_claimed` บน `users`, เพิ่ม `has_user_claimed_free_trial()`, และส่ง `trial_claimed` + `can_claim_trial` ใน `get_user_plan_status()`
   - **Instant 1-Click API & Anti-Abuse:** เพิ่ม `POST /api/subscription/claim-trial` (และให้ `/api/subscription/create-order` ที่ส่ง `plan_id="trial"` เรียก `_claim_free_trial_for_user()` โดยตรง) — เปิดใช้ทันทีไม่ต้องโอนเงิน/แนบสลิป, บล็อก Guest (`401`), กันรับซ้ำ (`409`), และกัน downgrade ผู้ที่ถือ `pro`/`founder` อยู่แล้ว (`400`) พร้อมคง `Kira Pro (฿129/30d)`, `Founder Pass (฿499/365d)` และบัญชี KBANK/PromptPay จริงของบอส 100%
   - **UI, LINE OA & Cache Bump:** อัปเดตการ์ดแพ็กเกจหน้าเว็บ + ปุ่มสถานะ `updateTrialButtonState()`, ทำความสะอาด bullet `Omni-Task Matrix` ในการ์ด `Kira Pro` เป็น `สแกนสลิป & ลบพื้นหลัง`, อัปเดตข้อความ LINE OA, และอัปเกรด SW Cache เป็น `kira-ai-cache-v2.9.8-trial30d` (`?v=20270102_v298_trial30d`)
   - **การทดสอบ:** `node --check` ผ่านทั้ง `script.js` & `sw.js`, `test_subscription_suite.py` **11/11**, `test_line_webhook.py` **ผ่านครบ**, `test_phase1_modular_suite.py` **5/5**, `test_auth_suite.py` **14/14**

## ✅ งานก่อนหน้าในสาย v2.9.8 (Kira 2027 / v3.0 — Phase 1: Modular Backend & Legacy Bloat Pruning)
13. **ผ่าตัดโครงสร้าง Backend เฟส 1 สู่สถาปัตยกรรมปี 2027 (`core/db.py`, `routers/*.py`, `app.py`, `templates/index.html`, `static/script.js`, `test_phase1_modular_suite.py`):**
   - **ย่อ `app.py` จาก `13,751 → 10,058 บรรทัด` (`-3,693 บรรทัด / -26.9%`):** แยก **`core/db.py`** (PostgreSQL + SQLite emergency failover) และแยก **5 Domain Routers**: `routers/study.py`, `routers/receipts.py` *(เก็บไว้ตามคำสั่งบอส)*, `routers/billing.py` *(คงบัญชี KBANK/PromptPay จริงของบอส 100%)*, `routers/share.py`, `routers/line_oa.py` พร้อมคง compatibility re-exports ใน `app.py`
   - **ตัดฟีเจอร์ส่วนเกินออก (404):** `tasks` (`Task Matrix`), `intake` (`External Intake / QR`), `notifications` (`Web Push`), `agent` (`Web Computer Use / OS Companion`), `ollama`, `mcp_hub`, `vault_sync`, `sovereign-status` — คง `GET /api/privacy/export-data` เฉพาะตารางที่ใช้งานจริง
   - **เก็บเครื่องมือตามคำสั่งบอสครบ:** **สแกนสลิป/จดรายจ่าย** (`/api/receipts/*` + `receipt-helper-modal`) และ **ลบพื้นหลัง `rmbg`** (`btn-tools-rmbg` + `rmbg-modal`)
   - **กำจัด Network Calls ขยะบนหน้า `/`:** เอา `src="/api/intake/qr.svg"` ออก, หยุด `fetch('/api/ollama/status')` ใน `checkEngineStatus()`, และหยุด startup poll `loadNotifications(false)` พร้อมซ่อนปุ่มเมนูฟีเจอร์ที่ตัดออก 6 รายการ
   - **รายงานสถานะใน `/api/health`:** เพิ่ม `architecture: {phase: "2027-phase-1-modular", routers: [...], pruned_legacy: [...]}`

## ✅ งานก่อนหน้าในสาย v2.9.8 (Kira Living Heart Engine v1.0 — Balanced Natural Mode สำหรับ Discord)
12. **Kira Living Heart Engine v1.0 (`kira_heart_engine.py`, `discord_bot.py`, `app.py`, `test_heart_engine_suite.py`):**
   - **แกนกลางอารมณ์และความสัมพันธ์ (`kira_heart_engine.py`, stdlib-only, LRU-bounded):** เปิดใช้งานชุด **`balanced_natural`** ใน **Discord ก่อน (`v2.9.8`)** พร้อมรองรับการขยายสู่ Web Chat ใน **Kira v3.0 ปีใหม่**
   - **Simulated Emotion & Decay:** แยกโหมดอารมณ์ไทย/อังกฤษ (`playful_banter`, `empathetic_warm`, `analytical_sharp`, `natural_chat`), ปรับแกนอารมณ์ต่อเนื่อง 4 มิติ (`valence`, `energy`, `warmth`, `playfulness`) พร้อม exponential decay คืนค่าปกติ (`half-life = 15 นาที`) โดยไม่หลุดตัวเลข float ดิบเข้าคำตอบ
   - **Relationship & Vibe Memory:** ตาราง `kira_heart_profiles` (SQLite/PostgreSQL portable UPDATE/INSERT) จำระดับความคุ้นเคย (`first_meet → close_regular`), สไตล์คุยของแต่ละคน, ความชอบตอบสั้น, และ 3 หัวข้อล่าสุด พร้อม persist แบบไม่บล็อก Event Loop
   - **Inner Monologue & Telemetry:** เชื่อมเข้า `discord_bot.query_kira_engine()`, เชื่อม `prune_heart_caches()` เข้า `_run_memory_hygiene_sweep()` + `prune_discord_caches()`, และรายงานสถานะ `heart_engine` ใน `GET /api/health`
   - **การทดสอบ:** `test_heart_engine_suite.py` **5/5 ผ่าน**, `test_discord_intelligence_suite.py` **18/18 ผ่าน**, `test_memory_hygiene_suite.py` **4/4 ผ่าน**

## ✅ งานก่อนหน้าในสาย v2.9.8 (แก้ปัญหา Discord Custom Emoji `:emoji_36:` ไม่เรนเดอร์)
11. **Discord Custom Emoji Auto-Resolver (`discord_bot.py`, `test_discord_intelligence_suite.py`):**
   - **ต้นเหตุจากภาพหน้าจอจริง:** คิระส่ง `สวัสดีค่ะ:emoji_36:` (bare shortcode) แทนแท็กเต็ม `<:emoji_36:1578875668916215868>` เนื่องจาก System Prompt เดิมฝังตัวอย่าง `<:emoji_36:...>` และยังไม่มี post-processing resolver แปลงชื่อเป็น ID จริงก่อนส่ง
   - **Auto-Resolver (`_build_emoji_lookup_map`, `resolve_discord_custom_emojis`):** แปลง `:name:`, backticked `` `:name:` ``/`` `<:name:...>` ``, placeholder `<:name:...>`, และแท็กที่ ID ผิดหรือขาด prefix animated `a:` ให้เป็น `<a?:name:id>` จริงของเซิร์ฟเวอร์ (merge ลำดับ `_channel_custom_emojis` → `bot.emojis` → `guild.emojis`) โดยเว้น fenced code block และรูปแบบเวลา `HH:MM:SS` พร้อมลบ `:emoji_NNN:` ที่ไม่มีอยู่จริง
   - **Prompt & Limit Cleanup:** ลบตัวอย่าง `<:emoji_36:...>` ออกจาก System Prompt, ย้ำให้ใช้แท็กเต็มเฉพาะตอนถูกชวนเล่น, และขยายเพดานรายการ `guild.emojis` จาก `40 → 80` (ครอบคลุมอีโมจิทั้งหมด 43 ตัวของเซิร์ฟเวอร์บอส)
   - **การทดสอบ:** `test_discord_intelligence_suite.py` **18/18 ผ่าน** (เพิ่มเทสต์ 18)

## ✅ งานก่อนหน้าในสาย v2.9.8 (โหมดคุยต่อเนื่อง 1-ต่อ-1 เฉพาะห้องคุยกับบอทใน Discord)
10. **Discord 1-on-1 Continuous Conversation Mode (`discord_bot.py`, `test_discord_intelligence_suite.py`):**
   - **ใช้เฉพาะห้องคุยกับบอท (`_is_kira_channel`):** เมื่อมีคนแท็ก/เรียกคิระใน `#คุยกับบอต` / `#kira` / `#bot-chat` และคิระตอบกลับ (`handle_kira_message`, `not recovered`) ระบบจะเปิด `_active_bot_sessions[channel_id]` ให้คนเดิมพิมพ์ต่อได้โดยไม่ต้องแท็ก `@Kira` ซ้ำ (ไม่เปิดในห้องทั่วไป `#general`)
   - **ตัดจบเมื่อมีคนแทรก & บอกลา:** ทันทีที่สมาชิกคนอื่นพิมพ์แทรกเข้ามาในห้อง (หรือมีการ Reply/แท็กคนอื่น, `@everyone`/`@here`, นินทาบุคคลที่สาม, หรือบอกลา/ด่าบอทใน `_SESSION_END_TOKENS`) ระบบจะล้าง session และติดธง `_session_interrupted_at[channel_id]` เพื่อหยุดต่อบทจนกว่าจะมีคนแท็กเรียกคิระใหม่อีกครั้ง
   - **หมดเวลาอัตโนมัติ (4 นาที):** `ACTIVE_SESSION_TTL_SECONDS = 240` วินาที ล้างอัตโนมัติเมื่อไม่มีการโต้ตอบและผ่าน `prune_discord_caches()`
   - **Telemetry & Tests:** แสดง `active_bot_sessions` ใน `get_bot_status()` (`/api/health`) และเพิ่มเทสต์ 16–17 (`test_discord_intelligence_suite.py` 17/17 ผ่าน)

## ✅ งานก่อนหน้าในสาย v2.9.8 (แก้ปัญหา Discord ออนไลน์แต่เงียบไม่ตอบจาก HTTP 429 & Render DB Failover)
9. **แก้ปัญหา Discord Bot ออนไลน์แต่ไม่ตอบข้อความ (`discord_bot.py`, `app.py`, `test_discord_intelligence_suite.py`):**
   - **ต้นเหตุหลักจาก Telemetry สดบน Render:** Render shared IP ชน Discord/Cloudflare `HTTPException: 429 Too Many Requests (error code: 0)` (`replies_sent: 0`, `recovery_runs: 2484`, `reconnects: 30`, `resumes: 124`) จากการที่ `recover_missed_mentions()` รันถี่ทุก 5 นาที + ทุก `on_ready`/`on_resumed`, ยิง `fetch_member` ซ้ำๆ และกวาดห้อง Log ของบอท Quark ทั้ง 10 ห้อง พอมีคนแท็กจริง `message.channel.typing()` ก็ชน 429 ล้มตั้งแต่ยังไม่ทันเรียกสมองกล แถม `_handled_message_ids` ล็อก ID ถาวรไม่ปลดล็อกเมื่อส่งไม่สำเร็จ
   - **429 Circuit Breaker & Zero-REST-Spam (`discord_bot.py`):** เพิ่ม `_is_rate_limit_error`, `_extract_retry_after`, `_note_rate_limit`, `_is_rate_limited_now`, ข้ามห้อง Log/ระบบ (`IGNORED_RECOVERY_CHANNEL_KEYWORDS`), แคช `guild.me` TTL 1 ชม., ลด history limit `80 → 25`, บังคับ cooldown ขั้นต่ำ `300s` และหยุด sweep ทันทีเมื่อโดน 429 พร้อมขยาย telemetry (`events_received`, `reply_failures`, `rate_limit_hits`, `rate_limited`, `rate_limit_cooldown_seconds`) ใน `/api/health`
   - **Non-Fatal Typing + Retry Sender + Rollback (`discord_bot.py`):** แยก `_safe_send_typing()` ให้ข้ามทันทีเมื่อโดน 429 ไม่ทำให้คำตอบพัง, เพิ่ม `_safe_discord_send()` (Retry-After + fallback `reply → channel.send`), และปลดล็อก `_handled_message_ids.discard(message.id)` เมื่อส่งไม่สำเร็จจริง
   - **Addressing Fix (`discord_bot.py`):** เพิ่ม raw `<@{bot_id}>` fallback ใน `_is_addressed_to_kira()` และอนุญาตคำทักทาย/ทดสอบสั้นๆ ในห้องเฉพาะบอท (`#คุยกับบอต`) ผ่าน `_DIRECT_BOT_PING_TOKENS`
   - **Supervisor Calm-Down & Postgres→SQLite Failover (`app.py`):** เพิ่มรอบกวาด watchdog จาก `5 นาที → 30 นาที`, พัก Reconnect `90–300s` เมื่อเจอ 429, และเพิ่ม SQLite emergency failover อัตโนมัติ (cooldown `120s` + `_ensure_sqlite_fallback_tables`) เมื่อ PostgreSQL หลุด เพื่อไม่ให้ `/api/chat` ตอบ HTTP 500 (รายงาน `database: "connected (sqlite-fallback)"` ใน `/api/health`)
   - **การทดสอบ:** `test_discord_intelligence_suite.py` **15/15 ผ่าน**, `test_memory_hygiene_suite.py` **4/4 ผ่าน**, `test_rust_hybrid_suite.py` **2 ผ่าน (1 skipped local wheel)**, และ simulated Postgres-to-SQLite failover + `/api/chat` HTTP 200 ผ่านครบ

## ✅ งานก่อนหน้าในสาย v2.9.8 (Hybrid Python + Safe Rust Core `kira_core_rs v0.1.0`)
8. **Kira Hybrid Python + Safe Rust Core Engine (`rust_core/`, `kira_rust_bridge.py`, `.github/workflows/build_rust_core.yml`, `rag_vault.py`, `living_knowledge.py`, `kira_purity.py`, `app.py`, `requirements.txt`, `test_rust_hybrid_suite.py`):**
   - **100% Safe Rust PyO3 Extension (`#![forbid(unsafe_code)]`, `abi3-py39`, GIL-released):** สร้างโมดูล `kira_core_rs v0.1.0` แพ็กคู่ (1) **Vector Search Engine** (`project_semantic_vector` 1024D Blake2b, `fold_vector` 128D, `cosine_similarity_l2`, และ `batch_cosine_json` แปลง/คำนวณเวกเตอร์ใน Rust โดยไม่สร้าง float heap ใน Python) และ (2) **Anti-ReDoS Text Sanitizer** (`sanitize_foreign_tokens` + `scrub_internal_model_slugs` ใช้ Rust linear-time $O(n)$ `regex`)
   - **GitHub Actions Linux Wheel CI → Render Prebuilt Install:** `.github/workflows/build_rust_core.yml` รัน `cargo test`, สร้าง `.whl` (`manylinux2014` x86_64), ทดสอบ `REQUIRE_RUST_CORE=1 pytest`, และอัปโหลดลง GitHub Release `rust-core-v0.1.0` ให้ `requirements.txt` บน Render ติดตั้งได้ทันทีภายในไม่กี่วินาทีโดยไม่กิน RAM ตอน Build
   - **Dual-Mode Architecture + Health Telemetry:** เชื่อมผ่าน `kira_rust_bridge.py` พร้อม Fallback กลับ Python 100% และรายงานสถานะ `rust_core` (`active`, `engine`, `version`, `safe_rust`) ใน `GET /api/health`

## ✅ งานก่อนหน้าในสาย v2.9.8 (Render OOM Hardening & Discord Fixes)
6. **แก้ปัญหา Render 512 MB OOM Alert (`app.py`, `living_knowledge.py`, `rag_vault.py`, `discord_bot.py`, `requirements.txt`, `test_memory_hygiene_suite.py`):**
   - **ถอด LangChain Bloat (~183.3 MB RAM saved):** ลบ `from langchain_groq import ChatGroq`, `langchain_core`, `langchain_community`, `langchain_text_splitters` ออกจาก `app.py` และ `requirements.txt` เปลี่ยนเป็น lightweight `_BaseMessage` (`__slots__`) และใช้ `duckduckgo_search.DDGS` โดยตรง — ลด RSS หลังโหลด `app+discord_bot` จาก **293.2 MB → 109.9 MB (-183.3 MB / -62.5%)**
   - **ป้องกัน Session & Base64 Memory Leak:** เปลี่ยน `user_sessions` เป็น LRU `OrderedDict` (`MAX_USER_SESSIONS = 35`, `MAX_SESSION_MESSAGES = 24`), ไม่เก็บ `data:image/...;base64` ลงใน session RAM หลังจบเทิร์น, จำกัด log hydration จาก DB ไว้ `LIMIT 36`, และลด query `/admin_boss` (`LIMIT 150`) + `/api/admin/subscription/orders` (`LIMIT 40`)
   - **ย่อเวกเตอร์ & จำกัด Query ฐานความรู้:** ปรับ `living_knowledge.py` ลด `_MAX_AUTO_GLOBAL_ENTRIES` จาก `800 → 200`, พับเวกเตอร์รุ่นใหม่เป็น 128D พร้อมรองรับ 1024D เก่าได้ 100%, ลด `search_living_knowledge` เป็น `LIMIT 120`, และจำกัด `rag_vault.py` query ที่ `LIMIT 160`
   - **Auto Memory Hygiene & Health Telemetry:** เพิ่ม `_run_memory_hygiene_sweep()` + `_run_memory_hygiene_loop()` ทุก 10 นาที (`gc.collect()` + Linux `malloc_trim(0)` + กวาดล้าง dict หมดอายุ) พร้อมแสดง `memory_rss_mb` และ `active_sessions` ใน `GET /api/health`
7. **แก้ปัญหาจริงจากการไล่อ่านแชต Discord `#🤖﹕𓊈คุยกับบอต𓊉` (`1551267922880635072`) (`discord_bot.py`, `test_discord_intelligence_suite.py`):**
   - **Thai No-Space Vocative & Topic `'มัน'` Fix:** แก้ `_is_direct_vocative_call()` ให้รองรับคำเรียกชื่อติดคำภาษาไทยที่ไม่เว้นวรรค (เช่น `"คิระลองส่ง..."`, `"คิระใช้อิโมจินี้..."`, `"คิระลองหาข้อมูล..."`, `"คิระว่าระหว่าง..."`) และปรับ `_THIRD_PERSON_KIRA_PATTERNS` แยก `'คิระมัน...'` (นินทา) ออกจาก `'คิระ มันมี'` / `'คิระ มันคืออะไร'` (ถามตรงถึงหัวข้อ)
   - **Guild Custom Emoji & Persistent Emoji Memory:** ส่งรายการ `guild.emojis` เข้า `query_kira_engine` เมื่อผู้ใช้ถามเรื่องอีโมจิ พร้อมบันทึก Custom Emoji ที่สมาชิกสอนลง `living_knowledge` (`channel:{channel_id}`, `category='channel_emoji'`) เพื่อไม่ให้หายหลัง Render รีสตาร์ต
   - **Vocative Call with Member `@Mention` as Topic:** ปรับ `_is_addressed_to_kira()` ให้ตอบเมื่อถูกเรียก `คิระ` ชัดเจนแม้มีการแท็กชื่อสมาชิกอื่นอยู่ในประโยค (เช่น `"คิระ คิดว่าคนชื่อนี้ <@ID> หล่อมั้ย"`) โดยยังบล็อกข้อความที่ขึ้นต้นด้วยแท็กคนอื่น และเพิ่มการแปลง `<@USER_ID>` ใน `_strip_kira_mentions()` ให้เห็นชื่อแสดงผลชัดเจน
   - **Safety Boundary Guard on Refusal Override:** เพิ่ม `_is_harm_or_disposal_query()` ป้องกันไม่ให้คำถามแนวอันตราย/กำจัดซากถูกปัดตอบเป็น `"ประเด็นนี้ไม่ขัดข้องค่ะ"`
   - **Custom Emoji Play & Refusal Loop + Anti-Interruption:** ขยาย `is_refusal_text()`, `_strip_discord_emojis()`, `HUMAN_DIRECTED_COOLDOWN = 120`, lean `commands.Bot` caching (`max_messages=80`, `chunk_guilds_at_startup=False`) และกัน Web error banner หลุดเข้า Discord

## ✅ งานก่อนหน้าในสาย v2.9.8 (Discord Intelligence)
5. **Discord Bot Social Awareness, Zero-Chatter & 2-Stage Critical Peer Review (`discord_bot.py`, `living_knowledge.py`, `test_discord_intelligence_suite.py`):**
   - **แก้ปัญหาคิระแทรกคนคุยกัน (`_is_addressed_to_kira` & `_room_observations`):** ไม่แทรกข้อความที่ `@mention` คนอื่น, กด Reply หาคนอื่น, พูดถึงคิระในบุคคลที่สาม (`"คิระมัน..."`, `"คุยกับคิระอยู่"`), ข้อความคุยเล่นระหว่างเพื่อน, หรือห้องที่หลายคนกำลังคุยโต้ตอบกันอยู่ แม้ในห้อง `#kira` / `#คุยกับบอท` พร้อมเก็บ `_room_observations` แบบเงียบ 10 นาทีเพื่อให้เข้าใจบริบทห้องเมื่อถูกแท็กเรียกจริง
   - **ลดความพร่ำพรือ (`Anti-Chatter Filter`):** ปรับ System Prompt ฝั่ง Discord ให้ตอบตรงประเด็นตั้งแต่ประโยคแรก ไม่มีคำเกริ่นน้ำ/คำปิด Call-Center, เพิ่ม regex กรอง opener/closer AI Slop ใน `clean_discord_reply`, และเพิ่ม `concise_telemetry=True` ใน `living_knowledge.build_living_knowledge_context`
   - **ยกระดับการคิดวิเคราะห์ (`2-Stage Critical Peer Review`):** สำหรับโจทย์วิเคราะห์/เปรียบเทียบ/โค้ด/ออกแบบ (`_assess_analytical_depth`) ใช้ 120B (`PREFERRED_PRO`) ร่างเชิงลึกจาก First Principles ใน `<think>` แล้วส่งต่อให้ Reviewer (`PREFERRED_FLASH` 27B) ตรวจตรรกะ ช่องโหว่ Edge Case และขัดเกลาให้เฉียบคม พร้อมขยาย `reply_context` จาก 150 → 900 ตัวอักษร

## ✅ งานก่อนหน้าในสาย v2.9.8 (Living Knowledge & Item 1–2)
4. **ระบบฐานความรู้สดอัปเดตต่อเนื่อง & Credibility Firewall (`living_knowledge.py`, `kira_purity.py`, `discord_bot.py`, `rag_vault.py`, `app.py`, `templates/admin.html`):**
   - สร้าง `living_knowledge.py` (`living_knowledge_entries` รองรับทั้ง SQLite และ PostgreSQL พร้อมดัชนี 1024D Vector + Multilingual N-gram Hybrid Search)
   - อัปเดตข้อมูลเข้าฐานความรู้อัตโนมัติทันทีจาก 4 ช่องทาง: (1) ผลการค้นคว้าเว็บสด (`_perform_autonomous_deep_search` -> `ingest_web_research_findings`), (2) URL ที่ส่งให้อ่าน (`ingest_url_knowledge`), (3) Knowledge Pulse ซิงค์ข่าว/เทคโนโลยีอัตโนมัติทุก 30 นาทีบนเซิร์ฟเวอร์ (`sync_public_world_knowledge_pulse`), และ (4) การป้อนสอน/อัปเดตข้อเท็จจริงในแชตและหน้า Admin โดยแยก Trust Level (`boss`, `web_verified`, `world_pulse`, `user_note`) พร้อม Anti-Poisoning/Injection Guard
   - เชื่อม `rag_vault.py` เข้าคลัง `__kira_global__` เพื่อให้เอกสารกลางพร้อมอ้างอิงข้ามผู้ใช้และข้ามแชต รวมถึง Discord และ Web Chat
   - ปรับ `discord_bot.py` ให้ดึง Live Clock (Asia/Bangkok พ.ศ. 2569 / ค.ศ. 2026) + Living Knowledge + Global RAG + อ่าน URL + ใช้ `_decide_search` เต็มรูปแบบ พร้อม Retry Guard เมื่อโมเดลหลุดคำแก้ตัว
   - เพิ่ม Anti-Stale-Cutoff Firewall ใน `kira_purity.py` (`has_stale_knowledge_disclaimer` / `sanitize_stale_knowledge_disclaimer`) กำจัดข้อความหลุด *"จำกัดถึง มิ.ย. 2567 / ฐานข้อมูลไม่อัปเดต"* ในทุกช่องทาง (Web / Discord / LINE)
   - เพิ่ม API `/api/knowledge/*` (`status`, `entries`, `ingest`, `sync`, `delete`) และแท็บ **`🧠 Living Knowledge`** ใน `/admin_boss` (`templates/admin.html`)

## ✅ งานก่อนหน้าในสาย v2.9.8 (Item 1 & Item 2)
1. **Version Sync & PWA Shortcuts Cleanup (Item 1):**
   - อัปเดต `KIRA_SYSTEM_VERSION = "2.9.8"`, `KIRA_RELEASE_DATA` ครบ 5 ภาษา (`TH/EN/ZH/KO/JA`), `templates/index.html` fallback title/tag, UA `KiraSandboxInspector/2.9.8`, และ `static/sw.js` (`kira-ai-cache-v2.9.8-polish` + `?v=20261115_v298_polish`)
   - อัปเดต `static/manifest.json` ให้มี PWA Shortcuts ครบทั้ง `Offline Vault` และ `Virtual Boardroom`
   - อัปเดต `test_canvas_share_suite.py`, `test_zero_silence_protocol.py`, `test_subscription_suite.py` ให้ตรงสเปก `v2.9.8` ล่าสุดทั้งหมด
2. **Multi-Device Modal & Checkout Responsive Polish (Item 1):**
   - แก้ไข Responsive `@media (max-width: 640px)` ใน `static/style.css` ครบทุก Modals ทั้ง 19 ตัว (ยืนยัน `cardOverflowX = false` และ `docOverflowX = false` บน `360px / 768px / 1280px`)
   - จัดระเบียบ `#boardroom-debate-modal` บนมือถือให้วาง `Roundtable Arena` เป็นกริด 2 คอลัมน์ไม่ซ้อนทับกัน และแถบ Setup Stack แนวตั้งครบช่อง
   - แก้ไข `#settings-modal` footer ให้อยู่บรรทัดเดียวสวยงาม, `#subscription-modal` checkout ให้อยู่ครบในกรอบพร้อม `129.00 ฿` ไม่ตกบรรทัด, `#rmbg-modal` tab bar, และ `#transcribe-modal` select width
3. **Production Ops, Payment Flow & `/admin_boss` Fixes (Item 2):**
   - แก้ไข `upload_subscription_slip` ใน `app.py` ให้คืน `"status": "pending_review"` & `"order_status": "pending_review"` อย่างถูกต้องเมื่อ AI ส่งต่อให้แอดมินตรวจ (ไม่อ้างสิทธิ์เปิดทันทีและไม่ส่ง welcome ก่อนตรวจ)
   - แก้ไข `static/script.js` และ `templates/admin.html` ให้นับ/แสดงผลและมีปุ่ม อนุมัติ/ปฏิเสธ สำหรับรายการ `pending_review` ครบถ้วน พร้อมเพิ่ม `startOrderStatusPolling` บนหน้าเว็บ
   - แก้ไข Date Filter ใน `/admin_boss` (`app.py`) ให้ใช้ parameterized `SUBSTR(CAST(timestamp AS TEXT), 1, 10)` รองรับทั้ง SQLite และ PostgreSQL
   - เพิ่ม in-page `#admin-slip-lightbox` ใน `templates/admin.html` แทน `window.open("")` เพื่อให้เปิดดูสลิปบนมือถือได้ลื่นไหล พร้อมจัด layout ฟอร์ม Dictionary บนมือถือ (`flex-col sm:flex-row`)

## 🛡️ กฎหลักและบริบทระบบที่คงอยู่เสมอ
- **บัญชีรับโอนของบอส (ห้ามเปลี่ยนแปลง):** นาย ศิวัช รอสวัสดิ์ • ธนาคารกสิกรไทย (KBANK) `004-9-99252-5` • PromptPay `004999252517585`
- **LINE OA Code:** คงโค้ด `/api/line/webhook` และ `/api/line/diagnostics` ไว้ครบถ้วน
- **Absolute Equality Auth:** ทุกคนล็อกอินผ่านฟอร์มมาตรฐานเดียวกัน ไม่มีปุ่ม Fast-Pass ส่วนตัว (`hasBossFastPassShortcut = false`)
- **Admin Dashboard:** `/admin_boss` (รหัสผ่าน Master Key `kira1234`) พร้อมปุ่ม Logout

## 📌 สิ่งที่ทำต่อในสเต็ปถัดไป
- เฝ้าติดตามการใช้งานจริงบน `https://kira-public-engine.onrender.com` (ยอดคำสั่งซื้อ KBANK/PromptPay, `/admin_boss`, และการโต้ตอบของ AI)
- วางแผนใหญ่สำหรับ **`Kira v3.0`** รับปีใหม่ตามกำหนดการของบอส
