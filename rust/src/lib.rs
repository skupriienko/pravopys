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
fn is_iotated(c: char) -> bool {
    matches!(c, 'я' | 'ю' | 'є' | 'ї' | 'Я' | 'Ю' | 'Є' | 'Ї')
}

#[inline]
fn is_confusable_apos(c: char) -> bool {
    matches!(c, '\'' | '`' | '´' | '‘' | 'ʼ')
}

#[inline]
fn is_word_char(c: char) -> bool {
    is_cyrillic(c)
        || is_latin(c)
        || c == '\u{0301}'
        || c == '\u{0300}'
        || c == '’'
        || is_confusable_apos(c)
}

#[inline]
fn is_backtick_apostrophe(chars: &[(usize, char)], pos: usize) -> bool {
    if pos == 0 || pos + 1 >= chars.len() {
        return false;
    }
    let mut prev = chars[pos - 1].1;
    if (prev == '\u{0301}' || prev == '\u{0300}') && pos >= 2 {
        prev = chars[pos - 2].1;
    }
    let next = chars[pos + 1].1;
    is_cyrillic(prev) && is_iotated(next)
}

fn match_protected_block_tag(rem: &str) -> Option<&'static str> {
    const TAGS: [&str; 6] = ["ref", "math", "code", "pre", "nowiki", "syntaxhighlight"];
    if !rem.starts_with('<') {
        return None;
    }
    let after = &rem[1..];
    for tag in TAGS {
        if after.len() >= tag.len() && after[..tag.len()].eq_ignore_ascii_case(tag) {
            let next_byte = after.as_bytes().get(tag.len()).copied();
            if matches!(next_byte, Some(b'>' | b'/' | b' ' | b'\t' | b'\n' | b'\r')) {
                return Some(tag);
            }
        }
    }
    None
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

        // Inline backtick code (skip Ukrainian backtick apostrophes like м`яч)
        if ch == '`' && !is_backtick_apostrophe(&chars, i) {
            let start = i;
            let mut j = i + 1;
            let mut closed = false;
            while j < n && chars[j].1 != '\n' {
                if chars[j].1 == '`' && !is_backtick_apostrophe(&chars, j) {
                    closed = true;
                    j += 1;
                    break;
                }
                j += 1;
            }
            if closed {
                protected.push(Span {
                    start,
                    end: j,
                    kind: "inline_code",
                });
                i = j;
                continue;
            }
        }

        let rem = slice_from(i);

        // URLs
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

        // MediaWiki links [[Target]] or [[Target|Display]]
        if rem.starts_with("[[") {
            let start = i;
            let mut j = i + 2;
            let mut pipe_pos: Option<usize> = None;
            let mut found = false;
            while j + 1 < n {
                if chars[j].1 == '\n' {
                    break;
                }
                if chars[j].1 == '|' && pipe_pos.is_none() {
                    pipe_pos = Some(j);
                } else if slice_from(j).starts_with("]]") {
                    if let Some(pp) = pipe_pos {
                        protected.push(Span {
                            start,
                            end: pp + 1,
                            kind: "mediawiki",
                        });
                        // Defer closing ]] by returning immediately to pp + 1 so display text is scanned
                        protected.push(Span {
                            start: j,
                            end: j + 2,
                            kind: "mediawiki",
                        });
                        i = pp + 1;
                    } else {
                        protected.push(Span {
                            start,
                            end: j + 2,
                            kind: "mediawiki",
                        });
                        i = j + 2;
                    }
                    found = true;
                    break;
                }
                j += 1;
            }
            if found {
                continue;
            }
        }

        // Skip closing ]] already protected by a piped wikilink
        if rem.starts_with("]]") && protected.iter().any(|sp| sp.start == i && sp.end == i + 2) {
            i += 2;
            continue;
        }

        // MediaWiki templates {{...}} (with nesting)
        if rem.starts_with("{{") {
            let start = i;
            let mut depth = 1usize;
            i += 2;
            while i < n && depth > 0 {
                let s = slice_from(i);
                if s.starts_with("{{") {
                    depth += 1;
                    i += 2;
                } else if s.starts_with("}}") {
                    depth -= 1;
                    i += 2;
                } else {
                    if chars[i].1 == '\n' {
                        line_count += 1;
                    }
                    i += 1;
                }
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

        // LaTeX $$...$$ or $...$
        if ch == '$' {
            if rem.starts_with("$$") {
                let start = i;
                let mut j = i + 2;
                let mut closed = false;
                while j + 1 < n {
                    if slice_from(j).starts_with("$$") {
                        j += 2;
                        closed = true;
                        break;
                    }
                    if chars[j].1 == '\n' {
                        line_count += 1;
                    }
                    j += 1;
                }
                if closed {
                    protected.push(Span {
                        start,
                        end: j,
                        kind: "latex",
                    });
                    i = j;
                    continue;
                }
            } else {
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
        }

        // Protected HTML/MediaWiki block tags (<ref>, <math>, <code>, <pre>, <nowiki>, <syntaxhighlight>)
        if let Some(tag_name) = match_protected_block_tag(rem) {
            let start = i;
            let mut j = i + 1 + tag_name.len();
            let mut self_closing = false;
            let mut open_closed = false;
            while j < n {
                if chars[j].1 == '\n' {
                    line_count += 1;
                }
                if chars[j].1 == '>' {
                    self_closing = j > 0 && chars[j - 1].1 == '/';
                    open_closed = true;
                    j += 1;
                    break;
                }
                j += 1;
            }
            if open_closed {
                if !self_closing {
                    let close_needle = format!("</{}", tag_name);
                    let mut k = j;
                    while k < n {
                        let s = slice_from(k);
                        if s.len() >= close_needle.len() && s[..close_needle.len()].eq_ignore_ascii_case(&close_needle) {
                            let mut end_k = k + close_needle.len();
                            while end_k < n && chars[end_k].1 != '>' {
                                end_k += 1;
                            }
                            if end_k < n && chars[end_k].1 == '>' {
                                j = end_k + 1;
                                break;
                            }
                        }
                        if chars[k].1 == '\n' {
                            line_count += 1;
                        }
                        k += 1;
                    }
                }
                protected.push(Span {
                    start,
                    end: j.min(n),
                    kind: "html_tag",
                });
                i = j.min(n);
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
        if ch == '"' && !(i > 0 && chars[i - 1].1.is_ascii_digit()) {
            typo_hits.push(TypoHit {
                start: i,
                end: i + 1,
                kind: "straight_quote",
            });
        }

        // Word tokenization
        if is_word_char(ch) {
            let raw_start = i;
            while i < n && is_word_char(chars[i].1) {
                if chars[i].1 == '`' && !is_backtick_apostrophe(&chars, i) {
                    break;
                }
                i += 1;
            }
            let mut start = raw_start;
            let mut end = i;
            while start < end && (chars[start].1 == '’' || is_confusable_apos(chars[start].1)) {
                start += 1;
            }
            while end > start && (chars[end - 1].1 == '’' || is_confusable_apos(chars[end - 1].1)) {
                end -= 1;
            }
            if start < end {
                let mut has_cyr = false;
                let mut has_lat = false;
                let mut has_conf_apos = false;
                for pos in start..end {
                    let c = chars[pos].1;
                    if is_cyrillic(c) {
                        has_cyr = true;
                        if is_russian_only(c) {
                            russian_hits.push(RussianHit { pos, ch: c });
                        }
                    } else if is_latin(c) {
                        has_lat = true;
                    } else if is_confusable_apos(c) {
                        has_conf_apos = true;
                    }
                }
                word_count += 1;
                if has_cyr {
                    cyrillic_word_count += 1;
                }
                if has_cyr && has_lat {
                    let b_start = chars[start].0;
                    let b_end = if end < n { chars[end].0 } else { text.len() };
                    mixed_tokens.push(MixedToken {
                        start,
                        end,
                        token: text[b_start..b_end].to_string(),
                    });
                }
                if has_cyr && has_conf_apos {
                    typo_hits.push(TypoHit {
                        start,
                        end,
                        kind: "ascii_apostrophe",
                    });
                }
            }
            if i == raw_start {
                i += 1;
            }
            continue;
        }

        i += 1;
    }

    protected.sort_by_key(|sp| sp.start);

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
    fn test_piped_wikilink_exposes_display_text() {
        let sample = "[[Проект (значення)|проект]] і [[Проект]]";
        let res = scan_text(sample);
        assert!(res.contains("\"cyrillic_word_count\":2"));
    }

    #[test]
    fn test_inch_mark_not_flagged_as_straight_quote() {
        let sample = "Монітор 15\" працює.";
        let res = scan_text(sample);
        assert!(!res.contains("\"straight_quote\""));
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
