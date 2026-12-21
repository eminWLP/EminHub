use serde_json::Value;
use std::collections::{BTreeSet, HashMap};
use unicode_normalization::{IsNormalized, UnicodeNormalization, is_nfkc_quick};

pub fn fold(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    fold_into(s, &mut out);
    out
}

pub(crate) fn fold_into(s: &str, out: &mut String) {
    out.clear();
    if s.is_ascii() {
        out.push_str(s);
        out.make_ascii_lowercase();
        return;
    }
    fn append(chars: impl Iterator<Item = char>, out: &mut String) {
        for c in chars.flat_map(char::to_lowercase) {
            match c {
                '\u{307}' => (),
                'ı' => out.push('i'),
                'ς' => out.push('σ'),
                'ß' => out.push_str("ss"),
                _ => out.push(c),
            }
        }
    }
    if is_nfkc_quick(s.chars()) == IsNormalized::Yes {
        append(s.chars(), out);
    } else {
        append(s.nfkc(), out);
    }
}
pub fn words(s: &str) -> impl Iterator<Item = &str> {
    s.split(|c: char| !c.is_alphanumeric())
        .filter(|s| !s.is_empty())
}
pub fn excerpt(s: &str, offset: usize, width: usize) -> String {
    let len = s.chars().count();
    if len <= width {
        return s.to_owned();
    }
    let start = offset.saturating_sub(width / 4).min(len - width);
    s.chars().skip(start).take(width).collect()
}

/// Translate a folded match back to the original line before clipping it.
/// A compatibility ligature expands, while a base plus accent may compose.
pub(crate) fn matched_excerpt(line: &str, folded_prefix: &str, width: usize) -> String {
    if line.len() <= width || line.chars().take(width + 1).count() <= width {
        return line.to_owned();
    }
    if line.is_ascii() {
        return excerpt(line, folded_prefix.len(), width);
    }
    // Compare decomposed widths, counting sharp s as two and ignoring the
    // combining dot removed by fold(). Do not allocate an offset table.
    let mut remaining = folded_prefix.nfkd().filter(|c| *c != '\u{307}').count();
    let mut offset = 0;
    for c in line.chars() {
        let mut units = 0;
        unicode_normalization::char::decompose_compatible(c, |part| {
            units += match part {
                '\u{307}' => 0,
                'ß' | 'ẞ' => 2,
                _ => 1,
            }
        });
        if remaining < units {
            break;
        }
        remaining -= units;
        offset += 1;
    }
    excerpt(line, offset, width)
}

// Score only query terms, retaining the full document length for BM25.
pub fn rank(query: &str, rows: &mut Vec<Value>, key: &str, limit: usize) {
    let q = fold(query);
    let terms: BTreeSet<_> = words(&q).collect();
    let mut df = HashMap::new();
    let mut lengths = 0;
    let stats: Vec<_> = rows
        .iter()
        .map(|row| {
            let text = fold(row[key].as_str().unwrap_or(""));
            let mut counts = HashMap::new();
            let mut len = 0;
            for word in words(&text) {
                len += 1;
                if let Some(&term) = terms.get(word) {
                    *counts.entry(term).or_insert(0u32) += 1;
                }
            }
            for &t in counts.keys() {
                *df.entry(t).or_insert(0u32) += 1;
            }
            lengths += len;
            (len, counts)
        })
        .collect();
    let n = rows.len() as f64;
    let avg = lengths.max(1) as f64 / n.max(1.);
    let mut scores: Vec<_> = stats
        .into_iter()
        .enumerate()
        .filter_map(|(i, (len, counts))| {
            if counts.is_empty() {
                return None;
            }
            let score: f64 = terms
                .iter()
                .filter_map(|t| {
                    let count = *counts.get(t)? as f64;
                    let freq = df[t] as f64;
                    Some(
                        (1. + (n - freq + 0.5) / (freq + 0.5)).ln() * count * 2.2
                            / (count + 1.2 * (0.25 + 0.75 * len as f64 / avg)),
                    )
                })
                .sum();
            Some((score, rows[i]["id"].as_i64().unwrap_or(i as i64), i))
        })
        .collect();
    scores.sort_by(|a, b| b.0.total_cmp(&a.0).then(b.1.cmp(&a.1)));
    *rows = scores
        .into_iter()
        .take(limit)
        .map(|(_, _, i)| rows[i].take())
        .collect();
}

#[test]
fn reused_fold_buffer_preserves_normalization() {
    let mut out = String::from("previous content");
    for input in [
        "KAMERA_42",
        "IŞIK İĞDE ı İ",
        "I\u{307} E\u{301}",
        "ﬃ Ⅷ ＦＩＬＭ",
        "Straße ẞ",
        "한글",
        "한",
        "🎥 🎬",
        "",
        "ΣΟΣ",
        "A\u{315}\u{300}",
    ] {
        let expected = input
            .nfkc()
            .flat_map(char::to_lowercase)
            .filter(|c| *c != '\u{307}')
            .map(|c| if c == 'ı' { 'i' } else { c })
            .collect::<String>()
            .replace('ß', "ss");
        fold_into(input, &mut out);
        assert_eq!(out, expected, "{input}");
    }
}

#[test]
fn turkish() {
    assert_eq!(fold("İŞ IŞIK ı Ş"), "iş işik i ş");
    let mut docs = vec![
        serde_json::json!({"text":"ışık gün"}),
        serde_json::json!({"text":"ışık"}),
        serde_json::json!({"text":"başka"}),
    ];
    rank("IŞIK", &mut docs, "text", 3);
    assert_eq!(docs.len(), 2);
    assert_eq!(docs[0]["text"], "ışık");
}
