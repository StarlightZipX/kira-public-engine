"""
🦀 KIRA HYBRID RUST BRIDGE (Dual-Mode Acceleration with 100% Python Fallback)
เชื่อมโมดูล `kira_core_rs` (100% Safe Rust PyO3) เข้าสู่สมองกล Python ของ Kira AI:
- Vector Search Engine (1024D Blake2b projection, 128D folding, batch JSON cosine scoring)
- Anti-ReDoS Text Sanitizer (O(n) foreign token leakage & internal model slug scrubbing)
หากเครื่องใดไม่มี `.whl` ของ Rust ระบบจะถอยกลับไปใช้โค้ด Python เดิมอัตโนมัติ 100%
"""

from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    import kira_core_rs as _rs
    RUST_CORE_AVAILABLE = True
    _RS_VERSION = str(_rs.engine_version())
except Exception:
    _rs = None
    RUST_CORE_AVAILABLE = False
    _RS_VERSION = None


def get_rust_core_status() -> Dict[str, Any]:
    """Return runtime status of Kira's Safe Rust extension for `/api/health`."""
    return {
        "active": RUST_CORE_AVAILABLE,
        "engine": "kira_core_rs" if RUST_CORE_AVAILABLE else "python_fallback",
        "version": _RS_VERSION or "fallback",
        "safe_rust": True,
        "features": ["vector_projection", "batch_cosine_json", "anti_redos_sanitizer"],
        "fallback_ready": True,
    }


def rs_project_semantic_vector(token_counts: Dict[str, int], dim: int) -> Optional[List[float]]:
    if not RUST_CORE_AVAILABLE or _rs is None:
        return None
    try:
        clean_counts = {str(k): int(v) for k, v in token_counts.items() if int(v) > 0}
        return list(_rs.project_semantic_vector(clean_counts, int(dim)))
    except Exception:
        return None


def rs_fold_vector(vec: Sequence[float], dim: int) -> Optional[List[float]]:
    if not RUST_CORE_AVAILABLE or _rs is None or not vec:
        return None
    try:
        return list(_rs.fold_vector([float(x) for x in vec], int(dim)))
    except Exception:
        return None


def rs_cosine_similarity_l2(vec_a: Sequence[float], vec_b: Sequence[float]) -> Optional[float]:
    if not RUST_CORE_AVAILABLE or _rs is None:
        return None
    try:
        return float(_rs.cosine_similarity_l2([float(x) for x in vec_a], [float(x) for x in vec_b]))
    except Exception:
        return None


def rs_batch_cosine_json(
    q_primary: Sequence[float],
    q_alt: Sequence[float],
    emb_jsons: Sequence[str],
) -> Optional[List[float]]:
    if not RUST_CORE_AVAILABLE or _rs is None:
        return None
    try:
        return list(
            _rs.batch_cosine_json(
                [float(x) for x in q_primary],
                [float(x) for x in q_alt],
                [s if isinstance(s, str) else "" for s in emb_jsons],
            )
        )
    except Exception:
        return None


def rs_sanitize_foreign_tokens(
    text: str,
    user_query: str,
    token_pairs: Sequence[Tuple[str, str]],
) -> Optional[str]:
    if not RUST_CORE_AVAILABLE or _rs is None:
        return None
    try:
        return str(_rs.sanitize_foreign_tokens(text, user_query or "", list(token_pairs)))
    except Exception:
        return None


def rs_scrub_internal_model_slugs(text: str, replacement: str = "Kira AI Core") -> Optional[str]:
    if not RUST_CORE_AVAILABLE or _rs is None:
        return None
    try:
        return str(_rs.scrub_internal_model_slugs(text, replacement))
    except Exception:
        return None
