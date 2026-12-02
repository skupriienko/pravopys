#![forbid(unsafe_code)]

use std::io::{self, BufRead, Write};
use std::str;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Span {
    pub start: usize,
    pub end: usize,
    pub kind: &'static str,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MixedToken {
    pub start: usize,
    pub end: usize,
    pub token: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RussianHit {
    pub pos: usize,
    pub ch: char,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TypoHit {
    pub start: usize,
    pub end: usize,
    pub kind: &'static str,
}

#[inline]
fn is_cyrillic(c: char) -> bool {
    matches!(c as u32, 0x0400..=0x04FF | 0x0500..=0x052F)
}

#[inline]
fn is_latin(c: char) -> bool {
    c.is_ascii_alphabetic()
}

#[inline]
fn is_russian_only(c: char) -> bool {
    matches!(c, 'ы' | 'э' | 'ъ' | 'ё' | 'Ы' | 'Э' | 'Ъ' | 'Ё')
}

#[inline]
fn is_word_char(c: char) -> bool {
    is_cyrillic(c) || is_latin(c) || c == '\u{0301}' || c == '\u{0300}' || c == '’' || c == '\''
}

fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 8);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

pub fn scan_text(text: &str) -> String {
    let chars: Vec<(usize, char)> = text.char_indices().collect();
    let n = chars.len();
    let mut protected: Vec<Span> = Vec::new();
    let mut mixed_tokens: Vec<MixedToken> = Vec::new();
    let mut russian_hits: Vec<RussianHit> = Vec::new();
    let mut typo_hits: Vec<TypoHit> = Vec::new();

    let mut i = 0usize;
    let mut line_count = if text.is_empty() { 0 } else { 1 };
    let mut word_count = 0usize;
    let mut cyrillic_word_count = 0usize;

    // 1. YAML Frontmatter at byte 0
    if text.starts_with("---\n") || text.starts_with("---\r\n") {
        if let Some(end_pos) = text[3..].find("\n---") {
            let end_byte = 3 + end_pos + 4;
            let mut end_char = n;
            for (ci, (bi, _)) in chars.iter().enumerate() {
                if *bi >= end_byte {
                    end_char = ci;
                    break;
                }
            }
            for &(_, c) in &chars[..end_char] {
                if c == '\n' {
                    line_count += 1;
                }
            }
            protected.push(Span {
                start: 0,
                end: end_char,
                kind: "frontmatter",
            });
            i = end_char;
        }
    }

    // Helper to get slice from char index
    let slice_from = |ci: usize| -> &str {
        if ci < n {
            &text[chars[ci].0..]
        } else {
            ""
        }
    };

    while i < n {
        let ch = chars[i].1;
        if ch == '\n' {
            line_count += 1;
        }

        // Fenced code blocks at start of line
        let at_line_start = i == 0 || chars[i - 1].1 == '\n';
        if at_line_start && (slice_from(i).starts_with("```") || slice_from(i).starts_with("~~~")) {
            let fence = if slice_from(i).starts_with("```") {
                "```"
            } else {
                "~~~"
            };
            let start = i;
            i += 3;
            while i < n {
                if chars[i].1 == '\n' {
                    line_count += 1;
                    if slice_from(i + 1).starts_with(fence) {
                        i += 4;
                        while i < n && chars[i].1 != '\n' {
                            i += 1;
                        }
                        break;
                    }
                }
                i += 1;
            }
            protected.push(Span {
                start,
                end: i.min(n),
                kind: "code_fence",
            });
            continue;
        }

        // Inline backtick code
        if ch == '`' {
            let start = i;
            i += 1;
            while i < n && chars[i].1 != '`' && chars[i].1 != '\n' {
                i += 1;
            }
            if i < n && chars[i].1 == '`' {
                i += 1;
            }
            protected.push(Span {
                start,
                end: i,
                kind: "inline_code",
            });
            continue;
        }

        // URLs
        let rem = slice_from(i);
        if rem.starts_with("https://") || rem.starts_with("http://") {
            let start = i;
            while i < n && !chars[i].1.is_whitespace() && !matches!(chars[i].1, ')' | ']' | '>' | '"' | '\'') {
                i += 1;
            }
            protected.push(Span {
                start,
                end: i,
                kind: "url",
            });
            continue;
        }

        // MediaWiki links [[...]] or templates {{...}}
        if rem.starts_with("[[") || rem.starts_with("{{") {
            let close = if rem.starts_with("[[") { "]]" } else { "}}" };
            let start = i;
            i += 2;
            while i < n {
                if slice_from(i).starts_with(close) {
                    i += 2;
                    break;
                }
                if chars[i].1 == '\n' {
                    line_count += 1;
                }
                i += 1;
            }
            protected.push(Span {
                start,
                end: i.min(n),
                kind: "mediawiki",
            });
            continue;
        }

        // Bracket citations [1], [12]
        if ch == '[' && i + 2 < n && chars[i + 1].1.is_ascii_digit() {
            let start = i;
            let mut j = i + 1;
            while j < n && chars[j].1.is_ascii_digit() {
                j += 1;
            }
            if j < n && chars[j].1 == ']' {
                protected.push(Span {
                    start,
                    end: j + 1,
                    kind: "citation",
                });
                i = j + 1;
                continue;
            }
        }

        // LaTeX $...$
        if ch == '$' && !rem.starts_with("$$") {
            let start = i;
            let mut j = i + 1;
            let mut closed = false;
            while j < n && chars[j].1 != '\n' {
                if chars[j].1 == '$' {
                    closed = true;
                    j += 1;
                    break;
                }
                j += 1;
            }
            if closed && j - start > 2 {
                protected.push(Span {
                    start,
                    end: j,
                    kind: "latex",
                });
                i = j;
                continue;
            }
        }

        // HTML tags <...>
        if ch == '<' && i + 1 < n && (chars[i + 1].1.is_ascii_alphabetic() || chars[i + 1].1 == '/' || chars[i + 1].1 == '!') {
            let start = i;
            let mut j = i + 1;
            while j < n && chars[j].1 != '>' && chars[j].1 != '\n' {
                j += 1;
            }
            if j < n && chars[j].1 == '>' {
                protected.push(Span {
                    start,
                    end: j + 1,
                    kind: "html_tag",
                });
                i = j + 1;
                continue;
            }
        }

        // Typography checks in prose
        if ch == ' ' && i + 1 < n && chars[i + 1].1 == ' ' {
            let start = i;
            while i < n && chars[i].1 == ' ' {
                i += 1;
            }
            typo_hits.push(TypoHit {
                start,
                end: i,
                kind: "double_space",
            });
            continue;
        }
        if ch == ' ' && i + 2 < n && chars[i + 1].1 == '-' && chars[i + 2].1 == ' ' {
            typo_hits.push(TypoHit {
                start: i,
                end: i + 3,
                kind: "spaced_hyphen",
            });
        }
        if ch == '"' {
            typo_hits.push(TypoHit {
                start: i,
                end: i + 1,
                kind: "straight_quote",
            });
        }

        // Word tokenization
        if is_word_char(ch) {
            let start = i;
            let mut has_cyr = false;
            let mut has_lat = false;
            let mut has_ascii_apos = false;
            while i < n && is_word_char(chars[i].1) {
                let c = chars[i].1;
                if is_cyrillic(c) {
                    has_cyr = true;
                    if is_russian_only(c) {
                        russian_hits.push(RussianHit { pos: i, ch: c });
                    }
                } else if is_latin(c) {
                    has_lat = true;
                } else if c == '\'' {
                    has_ascii_apos = true;
                }
                i += 1;
            }
            word_count += 1;
            if has_cyr {
                cyrillic_word_count += 1;
            }
            if has_cyr && has_lat {
                let b_start = chars[start].0;
                let b_end = if i < n { chars[i].0 } else { text.len() };
                mixed_tokens.push(MixedToken {
                    start,
                    end: i,
                    token: text[b_start..b_end].to_string(),
                });
            }
            if has_cyr && has_ascii_apos {
                typo_hits.push(TypoHit {
                    start,
                    end: i,
                    kind: "ascii_apostrophe",
                });
            }
            continue;
        }

        i += 1;
    }

    // Build JSON output without external dependencies
    let mut json = String::with_capacity(512);
    json.push('{');
    json.push_str(&format!(
        "\"backend\":\"rust\",\"char_count\":{},\"line_count\":{},\"word_count\":{},\"cyrillic_word_count\":{},",
        n, line_count, word_count, cyrillic_word_count
    ));

    json.push_str("\"protected_spans\":[");
    for (idx, sp) in protected.iter().enumerate() {
        if idx > 0 {
            json.push(',');
        }
        json.push_str(&format!("[{},{},{}]", sp.start, sp.end, json_escape(sp.kind)));
    }
    json.push_str("],");

    json.push_str("\"mixed_script_tokens\":[");
    for (idx, mt) in mixed_tokens.iter().enumerate() {
        if idx > 0 {
            json.push(',');
        }
        json.push_str(&format!("[{},{},{}]", mt.start, mt.end, json_escape(&mt.token)));
    }
    json.push_str("],");

    json.push_str("\"russian_letter_hits\":[");
    for (idx, rh) in russian_hits.iter().enumerate() {
        if idx > 0 {
            json.push(',');
        }
        let mut buf = [0u8; 4];
        let s = rh.ch.encode_utf8(&mut buf);
        json.push_str(&format!("[{},{}]", rh.pos, json_escape(s)));
    }
    json.push_str("],");

    json.push_str("\"typography_hits\":[");
    for (idx, th) in typo_hits.iter().enumerate() {
        if idx > 0 {
            json.push(',');
        }
        json.push_str(&format!("[{},{},{}]", th.start, th.end, json_escape(th.kind)));
    }
    json.push_str("]}");
    json
}

pub fn run_stdio_worker<R: BufRead, W: Write>(mut reader: R, mut writer: W) -> io::Result<()> {
    let mut header = String::new();
    loop {
        header.clear();
        let n = reader.read_line(&mut header)?;
        if n == 0 {
            return Ok(());
        }
        let byte_len: usize = header
            .trim()
            .parse()
            .map_err(|err| io::Error::new(io::ErrorKind::InvalidData, err))?;
        let mut buf = vec![0u8; byte_len];
        reader.read_exact(&mut buf)?;
        let out = match str::from_utf8(&buf) {
            Ok(text) => scan_text(text),
            Err(_) => String::from("{\"error\":\"invalid_utf8\"}"),
        };
        let resp_header = format!("{}\n", out.len());
        writer.write_all(resp_header.as_bytes())?;
        writer.write_all(out.as_bytes())?;
        writer.flush()?;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn test_scan_protected_and_mixed_script() {
        let sample = "Текст з м'ячем `code` та [1] і словом пiдпис и ы \"лапки\".";
        let res = scan_text(sample);
        assert!(res.contains("\"inline_code\""));
        assert!(res.contains("\"citation\""));
        assert!(res.contains("\"mixed_script_tokens\":[["));
        assert!(res.contains("\"russian_letter_hits\":[["));
        assert!(res.contains("\"ascii_apostrophe\""));
        assert!(res.contains("\"straight_quote\""));
    }

    #[test]
    fn test_safe_stdio_worker_roundtrip() {
        let sample = "Привіт, світе!";
        let framed = format!("{}\n{}", sample.len(), sample);
        let mut out = Vec::new();
        run_stdio_worker(Cursor::new(framed.as_bytes()), &mut out).unwrap();
        let reply = String::from_utf8(out).unwrap();
        assert!(reply.contains("\"cyrillic_word_count\":2"));
        assert!(reply.contains("\"backend\":\"rust\""));
    }

    #[test]
    fn test_frontmatter_line_count_parity() {
        let sample = "---\ntitle: Тест\ndate: 2026-01-01\n---\nПерший рядок.\nДругий рядок.";
        let res = scan_text(sample);
        assert!(res.contains("\"line_count\":6"));
    }
}
