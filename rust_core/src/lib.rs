#![forbid(unsafe_code)]

use blake2::digest::consts::U16;
use blake2::digest::Digest;
use regex::{Regex, RegexBuilder};
use std::collections::HashMap;
use std::sync::OnceLock;

type Blake2b16 = blake2::Blake2b<U16>;

pub const ENGINE_VERSION: &str = "0.1.0";

fn re_ar_ask() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[\u{0600}-\u{06FF}\u{0750}-\u{077F}\u{08A0}-\u{08FF}]").expect("valid ar regex"))
}

fn re_ar_paren() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"\s*[\(（][\u{0600}-\u{06FF}\s\-/]+[\)）]").expect("valid ar paren regex"))
}

fn re_ar_strip() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"[\u{0600}-\u{06FF}\u{0750}-\u{077F}\u{08A0}-\u{08FF}\u{FB50}-\u{FDFF}\u{FE70}-\u{FEFF}]+")
            .expect("valid ar strip regex")
    })
}

fn re_zh_range() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[\u{4E00}-\u{9FFF}]").expect("valid zh range regex"))
}

fn re_zh_paren() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"\s*[\(（][\u{4E00}-\u{9FFF}\s與与及和、·\-/]+[\)）]").expect("valid zh paren regex")
    })
}

fn re_zh_strip() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[\u{4E00}-\u{9FFF}\u{3400}-\u{4DBF}]+").expect("valid zh strip regex"))
}

fn re_cyrillic() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[\u{0400}-\u{04FF}]+").expect("valid cyrillic regex"))
}

fn re_hebrew() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[\u{0590}-\u{05FF}]+").expect("valid hebrew regex"))
}

fn re_thai_kong() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"ของ\s+([\u{0E01}-\u{0E5B}])").expect("valid thai regex"))
}

fn re_multi_spaces() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r" {2,}").expect("valid space regex"))
}

fn re_internal_model_slugs() -> &'static [Regex] {
    static RE_LIST: OnceLock<Vec<Regex>> = OnceLock::new();
    RE_LIST.get_or_init(|| {
        let patterns = [
            r"\b(?:openai/)?gpt-?oss-(?:120b|20b)\b",
            r"\bqwen/?qwen3\.?8?-27b\b",
            r"\bnvidia/nemotron-[a-z0-9._:-]+\b",
            r"\bdots-studio/dots-[a-z0-9._:-]+\b",
        ];
        patterns
            .iter()
            .map(|p| {
                RegexBuilder::new(p)
                    .case_insensitive(true)
                    .build()
                    .expect("valid internal slug regex")
            })
            .collect()
    })
}

/// Exact Blake2b-16 multi-hash semantic projection matching `rag_vault.compute_semantic_vector`.
pub fn project_semantic_vector_core(token_counts: &HashMap<String, usize>, dim: usize) -> Vec<f64> {
    if dim == 0 {
        return Vec::new();
    }
    let mut vec = vec![0.0_f64; dim];
    if token_counts.is_empty() {
        return vec;
    }

    for (feat, &tf) in token_counts {
        if tf == 0 {
            continue;
        }
        let mut weight = 1.0 + (tf as f64).ln_1p();
        if feat.starts_with("concept:") {
            weight *= 2.45;
        } else if feat.starts_with("w:")
            || feat.starts_with("seg:")
            || feat.starts_with("bg:")
            || feat.starts_with("cjk2:")
        {
            weight *= 1.70;
        } else if feat.starts_with("ng4:") {
            weight *= 1.40;
        }

        let mut hasher = Blake2b16::new();
        hasher.update(feat.as_bytes());
        let digest = hasher.finalize();

        let h1 = u32::from_le_bytes([digest[0], digest[1], digest[2], digest[3]]);
        let h2 = u32::from_le_bytes([digest[4], digest[5], digest[6], digest[7]]);
        let h3 = u32::from_le_bytes([digest[8], digest[9], digest[10], digest[11]]);
        let h4 = u32::from_le_bytes([digest[12], digest[13], digest[14], digest[15]]);

        let slots = [(h1, 1.0_f64), (h2, 0.65_f64), (h3, 0.45_f64), (h4, 0.30_f64)];
        for (h, factor) in slots {
            let idx = (h as usize) % dim;
            let sign = if (h & 0x10000) == 0 { 1.0_f64 } else { -1.0_f64 };
            vec[idx] += sign * (weight * factor);
        }
    }

    let norm = vec.iter().map(|v| v * v).sum::<f64>().sqrt();
    if norm > 1e-9 {
        let inv = 1.0 / norm;
        for v in &mut vec {
            *v = ((*v * inv) * 100000.0).round() / 100000.0;
        }
    }
    vec
}

/// Deterministic folded vector matching `living_knowledge._fold_vector` (L2 normalized, 3 decimals).
pub fn fold_vector_core(vec: &[f64], dim: usize) -> Vec<f64> {
    if vec.is_empty() || dim == 0 {
        return Vec::new();
    }
    let mut folded = vec![0.0_f64; dim];
    for (idx, &val) in vec.iter().enumerate() {
        if val != 0.0 {
            folded[idx % dim] += val;
        }
    }
    let norm = folded.iter().map(|v| v * v).sum::<f64>().sqrt();
    if norm > 0.0 {
        for v in &mut folded {
            *v = ((*v / norm) * 1000.0).round() / 1000.0;
        }
    }
    folded
}

/// L2 cosine similarity clamped to `[0.0, 1.0]`.
pub fn cosine_similarity_l2_core(vec_a: &[f64], vec_b: &[f64]) -> f64 {
    let min_len = vec_a.len().min(vec_b.len());
    if min_len == 0 {
        return 0.0;
    }
    let dot: f64 = vec_a[..min_len]
        .iter()
        .zip(&vec_b[..min_len])
        .map(|(a, b)| a * b)
        .sum();
    dot.clamp(0.0, 1.0)
}

/// Zero-Python-heap batch cosine scorer directly from serialized `embedding_json` rows.
/// Supports both 1024D (`q_primary`) and compact 128D (`q_alt`) vectors seamlessly.
pub fn batch_cosine_json_core(
    q_primary: &[f64],
    q_alt: &[f64],
    emb_jsons: &[String],
) -> Vec<f64> {
    emb_jsons
        .iter()
        .map(|raw| {
            let trimmed = raw.trim();
            if trimmed.is_empty() {
                return 0.0;
            }
            match serde_json::from_str::<Vec<f64>>(trimmed) {
                Ok(r_vec) if !r_vec.is_empty() => {
                    let target_q = if !q_alt.is_empty() && r_vec.len() == q_alt.len() {
                        q_alt
                    } else {
                        q_primary
                    };
                    cosine_similarity_l2_core(target_q, &r_vec)
                }
                _ => 0.0,
            }
        })
        .collect()
}

/// Linear-time O(n) Anti-ReDoS foreign token leakage sanitizer matching `kira_purity.sanitize_foreign_token_leakage`.
pub fn sanitize_foreign_tokens_core(
    text: &str,
    user_query: &str,
    token_map: &[(String, String)],
) -> String {
    if text.is_empty() {
        return String::new();
    }
    let uq_low = user_query.to_lowercase();

    let user_asked_arabic = re_ar_ask().is_match(user_query)
        || [
            "ภาษาอาหรับ",
            "ตัวอาหรับ",
            "แปลอาหรับ",
            "arabic",
            "อิสลาม",
            "กุรอาน",
            "อัลกุรอาน",
        ]
        .iter()
        .any(|k| uq_low.contains(k));

    let user_asked_chinese = re_zh_range().is_match(user_query)
        || [
            "ภาษาจีน",
            "ตัวจีน",
            "แปลจีน",
            "อักษรจีน",
            "พินอิน",
            "pinyin",
            "chinese",
            "mandarin",
        ]
        .iter()
        .any(|k| uq_low.contains(k))
        || ["ฌ้อปาอ๋อง", "เซี่ยงอวี่", "หลิวปัง", "สามก๊ก", "ไซฮั่น", "ฉู่", "ฮั่น"]
            .iter()
            .any(|k| user_query.contains(k));

    let user_asked_cyrillic = re_cyrillic().is_match(user_query)
        || ["ภาษารัสเซีย", "russian", "cyrillic", "ซีริลลิก"]
            .iter()
            .any(|k| uq_low.contains(k));

    let user_asked_hebrew = re_hebrew().is_match(user_query)
        || ["ฮีบรู", "hebrew", "ยิว"]
            .iter()
            .any(|k| uq_low.contains(k));

    let mut t = text.to_owned();
    for (tok, th_meaning) in token_map {
        if tok.is_empty() {
            continue;
        }
        let is_ar = re_ar_ask().is_match(tok);
        let is_zh = re_zh_range().is_match(tok);
        if (is_ar && user_asked_arabic) || (is_zh && user_asked_chinese) {
            continue;
        }
        if t.contains(tok.as_str()) {
            t = t.replace(tok.as_str(), th_meaning.as_str());
        }
    }

    if !user_asked_arabic {
        t = re_ar_paren().replace_all(&t, "").into_owned();
        t = re_ar_strip().replace_all(&t, "").into_owned();
    }
    if !user_asked_chinese {
        t = re_zh_paren().replace_all(&t, "").into_owned();
        t = re_zh_strip().replace_all(&t, "").into_owned();
    }
    if !user_asked_cyrillic {
        t = re_cyrillic().replace_all(&t, "").into_owned();
    }
    if !user_asked_hebrew {
        t = re_hebrew().replace_all(&t, "").into_owned();
    }

    t = re_thai_kong().replace_all(&t, "ของ$1").into_owned();
    t = re_multi_spaces().replace_all(&t, " ").into_owned();
    t
}

/// Linear-time O(n) Anti-ReDoS scrubber for internal backend model slugs.
pub fn scrub_internal_model_slugs_core(text: &str, replacement: &str) -> String {
    if text.is_empty() {
        return String::new();
    }
    let mut out = text.to_owned();
    for re in re_internal_model_slugs() {
        out = re.replace_all(&out, replacement).into_owned();
    }
    out
}

#[cfg(feature = "python")]
mod py_bindings {
    use super::*;
    use pyo3::prelude::*;

    #[pyfunction]
    fn engine_version() -> &'static str {
        ENGINE_VERSION
    }

    #[pyfunction]
    fn project_semantic_vector(
        py: Python<'_>,
        token_counts: HashMap<String, usize>,
        dim: usize,
    ) -> Vec<f64> {
        py.allow_threads(move || project_semantic_vector_core(&token_counts, dim))
    }

    #[pyfunction]
    fn fold_vector(py: Python<'_>, vec: Vec<f64>, dim: usize) -> Vec<f64> {
        py.allow_threads(move || fold_vector_core(&vec, dim))
    }

    #[pyfunction]
    fn cosine_similarity_l2(vec_a: Vec<f64>, vec_b: Vec<f64>) -> f64 {
        cosine_similarity_l2_core(&vec_a, &vec_b)
    }

    #[pyfunction]
    fn batch_cosine_json(
        py: Python<'_>,
        q_primary: Vec<f64>,
        q_alt: Vec<f64>,
        emb_jsons: Vec<String>,
    ) -> Vec<f64> {
        py.allow_threads(move || batch_cosine_json_core(&q_primary, &q_alt, &emb_jsons))
    }

    #[pyfunction]
    fn sanitize_foreign_tokens(
        py: Python<'_>,
        text: String,
        user_query: String,
        token_map: Vec<(String, String)>,
    ) -> String {
        py.allow_threads(move || sanitize_foreign_tokens_core(&text, &user_query, &token_map))
    }

    #[pyfunction]
    fn scrub_internal_model_slugs(text: String, replacement: String) -> String {
        scrub_internal_model_slugs_core(&text, &replacement)
    }

    #[pymodule]
    fn kira_core_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(engine_version, m)?)?;
        m.add_function(wrap_pyfunction!(project_semantic_vector, m)?)?;
        m.add_function(wrap_pyfunction!(fold_vector, m)?)?;
        m.add_function(wrap_pyfunction!(cosine_similarity_l2, m)?)?;
        m.add_function(wrap_pyfunction!(batch_cosine_json, m)?)?;
        m.add_function(wrap_pyfunction!(sanitize_foreign_tokens, m)?)?;
        m.add_function(wrap_pyfunction!(scrub_internal_model_slugs, m)?)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    #[test]
    fn test_vector_projection_and_folding_l2() {
        let mut counts = HashMap::new();
        counts.insert("concept:finance".to_string(), 2);
        counts.insert("w:revenue".to_string(), 3);
        counts.insert("seg:รายรับ".to_string(), 1);

        let vec = project_semantic_vector_core(&counts, 1024);
        assert_eq!(vec.len(), 1024);
        let sq_norm: f64 = vec.iter().map(|v| v * v).sum();
        assert!((sq_norm - 1.0).abs() < 1e-3, "expected L2 norm ~1.0, got {sq_norm}");

        let folded = fold_vector_core(&vec, 128);
        assert_eq!(folded.len(), 128);
        let sim_self = cosine_similarity_l2_core(&vec, &vec);
        assert!((sim_self - 1.0).abs() < 1e-3);
    }

    #[test]
    fn test_batch_cosine_json_mixed_dims() {
        let mut counts = HashMap::new();
        counts.insert("w:kira".to_string(), 2);
        let q_1024 = project_semantic_vector_core(&counts, 1024);
        let q_128 = fold_vector_core(&q_1024, 128);

        let j_1024 = serde_json::to_string(&q_1024).unwrap();
        let j_128 = serde_json::to_string(&q_128).unwrap();
        let scores = batch_cosine_json_core(
            &q_1024,
            &q_128,
            &[j_1024, j_128, "corrupt_json".to_string(), "".to_string()],
        );
        assert_eq!(scores.len(), 4);
        assert!(scores[0] > 0.99);
        assert!(scores[1] > 0.99);
        assert_eq!(scores[2], 0.0);
        assert_eq!(scores[3], 0.0);
    }

    #[test]
    fn test_foreign_token_sanitizer_and_redos_speed() {
        let map = vec![
            ("战术".to_string(), "ยุทธวิธี".to_string()),
            ("موجود".to_string(), "ตัวตน".to_string()),
        ];
        let out = sanitize_foreign_tokens_core(
            "แผน战术ของ เรามี (موجود) ชัดเจน และไม่มี อักษรรัสเซีย привет",
            "วางแผนงานให้หน่อย",
            &map,
        );
        assert!(out.contains("ยุทธวิธี"));
        assert!(out.contains("ของเรามี"));
        assert!(!out.contains("привет"));
        assert!(!out.contains("موجود"));

        // Preserve Chinese when user specifically asked about Chinese
        let keep_zh = sanitize_foreign_tokens_core("คำว่า 战术 แปลว่ายุทธวิธี", "แปลภาษาจีน 战术", &map);
        assert!(keep_zh.contains("战术"));

        // Anti-ReDoS linear time on 50,000-char pathological input
        let stress = "a ".repeat(25_000) + "(ไม่มีวงเล็บปิด中文) gpt-oss-120b";
        let start = Instant::now();
        let cleaned = sanitize_foreign_tokens_core(&stress, "hello", &map);
        let scrubbed = scrub_internal_model_slugs_core(&cleaned, "Kira AI Core");
        let elapsed_ms = start.elapsed().as_millis();
        assert!(elapsed_ms < 200, "unexpected slow regex execution: {elapsed_ms} ms");
        assert!(scrubbed.contains("Kira AI Core"));
        assert!(!scrubbed.contains("gpt-oss-120b"));
    }
}
