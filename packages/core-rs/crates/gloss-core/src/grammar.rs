//! Composable Layout Algebra Parser (`living_grammar.py:parse_layout_algebra` exact parity port).
//! Single source of truth for Python engine, Rust CLI, and Browser WASM Canvas.

use serde_json::{json, Map, Value};

fn map_view_alias(low: &str) -> Option<&'static str> {
    match low {
        "fig" | "figure" => Some("figure"),
        "graph" => Some("graph"),
        "table" => Some("table"),
        "inspector" | "inspect" => Some("inspector"),
        "epistemic" | "trust" => Some("epistemic"),
        "comments" | "comment" => Some("comments"),
        "source" | "code" => Some("source"),
        "legend" => Some("legend"),
        "story" => Some("story"),
        "artifact" => Some("artifact"),
        _ => None,
    }
}

fn is_bare_view_keyword(low: &str) -> bool {
    matches!(
        low,
        "graph"
            | "table"
            | "inspector"
            | "inspect"
            | "epistemic"
            | "trust"
            | "comments"
            | "source"
            | "legend"
            | "story"
    )
}

fn tokenize_layout(raw: &str) -> Result<Vec<String>, String> {
    let b = raw.as_bytes();
    let n = b.len();
    let mut i = 0usize;
    let mut toks = Vec::new();
    while i < n {
        while i < n && b[i].is_ascii_whitespace() {
            i += 1;
        }
        if i >= n {
            break;
        }
        let c = b[i];
        if matches!(c, b'(' | b')' | b'[' | b']' | b',' | b'|' | b'/' | b'*') {
            toks.push((c as char).to_string());
            i += 1;
            continue;
        }
        if c == b'@' {
            let start = i;
            i += 1;
            let num_start = i;
            while i < n && b[i].is_ascii_digit() {
                i += 1;
            }
            if i == num_start {
                let end = (start + 16).min(n);
                return Err(format!("Unexpected token near {:?}", &raw[start..end]));
            }
            if i < n && b[i] == b'.' {
                let dot = i;
                i += 1;
                let frac_start = i;
                while i < n && b[i].is_ascii_digit() {
                    i += 1;
                }
                if i == frac_start {
                    i = dot;
                }
            }
            toks.push(raw[start..i].to_string());
            continue;
        }
        if c.is_ascii_alphanumeric() || matches!(c, b'_' | b'.' | b':' | b'-') {
            let start = i;
            while i < n && (b[i].is_ascii_alphanumeric() || matches!(b[i], b'_' | b'.' | b':' | b'-'))
            {
                i += 1;
            }
            toks.push(raw[start..i].to_string());
            continue;
        }
        let end = (i + 16).min(n);
        return Err(format!("Unexpected token near {:?}", &raw[i..end]));
    }
    Ok(toks)
}

struct Parser {
    tokens: Vec<String>,
    idx: usize,
    figs: Vec<String>,
    views: Vec<Value>,
    has_composable: bool,
}

fn round_dp(v: f64, dp: i32) -> f64 {
    let f = 10f64.powi(dp);
    (v * f).round() / f
}

impl Parser {
    fn peek(&self) -> Option<&str> {
        self.tokens.get(self.idx).map(|s| s.as_str())
    }

    fn consume(&mut self, expected: Option<&str>) -> Result<String, String> {
        let Some(tok) = self.tokens.get(self.idx).cloned() else {
            return Err("Unexpected end of layout expression.".to_string());
        };
        if let Some(exp) = expected {
            if tok != exp {
                return Err(format!("Expected {exp:?}, got {tok:?}."));
            }
        }
        self.idx += 1;
        Ok(tok)
    }

    fn push_fig_unique(&mut self, fig: &str) {
        if !self.figs.iter().any(|f| f == fig) {
            self.figs.push(fig.to_string());
        }
    }

    fn maybe_weight(&mut self) -> Result<Option<f64>, String> {
        if let Some(tok) = self.peek() {
            if tok.starts_with('@') {
                let t = self.consume(None)?;
                let val: f64 = t[1..]
                    .parse()
                    .map_err(|_| format!("Invalid split weight {t:?}; expected positive number."))?;
                if !val.is_finite() || val <= 0.0 {
                    return Err(format!(
                        "Invalid split weight {t:?}; expected positive number."
                    ));
                }
                return Ok(Some(round_dp(val, 6)));
            }
        }
        Ok(None)
    }

    fn attach_weights(op: &str, items: Vec<Value>) -> Value {
        let any_w = items.iter().any(|ch| ch.get("weight").is_some());
        if any_w {
            let raw_w: Vec<f64> = items
                .iter()
                .map(|ch| ch.get("weight").and_then(|v| v.as_f64()).unwrap_or(1.0))
                .collect();
            let sum: f64 = raw_w.iter().sum();
            let total = if sum == 0.0 { 1.0 } else { sum };
            let weights: Vec<f64> = raw_w.into_iter().map(|w| round_dp(w / total, 4)).collect();
            json!({ "op": op, "children": items, "weights": weights })
        } else {
            json!({ "op": op, "children": items })
        }
    }

    fn parse_col(&mut self) -> Result<Value, String> {
        let mut items = vec![self.parse_row()?];
        while self.peek() == Some("/") {
            self.consume(Some("/"))?;
            items.push(self.parse_row()?);
        }
        if items.len() == 1 {
            Ok(items.pop().unwrap())
        } else {
            Ok(Self::attach_weights("col", items))
        }
    }

    fn parse_row(&mut self) -> Result<Value, String> {
        let mut items = vec![self.parse_weighted_atom()?];
        while self.peek() == Some("|") {
            self.consume(Some("|"))?;
            items.push(self.parse_weighted_atom()?);
        }
        if items.len() == 1 {
            Ok(items.pop().unwrap())
        } else {
            Ok(Self::attach_weights("row", items))
        }
    }

    fn parse_weighted_atom(&mut self) -> Result<Value, String> {
        let mut node = self.parse_atom()?;
        if let Some(w) = self.maybe_weight()? {
            if let Value::Object(ref mut obj) = node {
                obj.insert("weight".to_string(), json!(w));
            }
        }
        Ok(node)
    }

    fn parse_view_token(&mut self, tok: &str) -> Result<Value, String> {
        if let Some((raw_kind, raw_target)) = tok.split_once(':') {
            let kind_low = raw_kind.trim().to_ascii_lowercase();
            let Some(comp) = map_view_alias(&kind_low) else {
                return Err(format!("Unknown view element type {raw_kind:?}."));
            };
            self.has_composable = true;
            let target = raw_target.trim();
            let mut props = Map::new();
            let mut ref_entry = Map::new();
            ref_entry.insert("component".to_string(), json!(comp));

            if comp == "artifact" {
                if target.is_empty() {
                    return Err("`artifact:<artifact_id>` requires an artifact ID.".to_string());
                }
                props.insert("artifact_id".to_string(), json!(target));
                ref_entry.insert("artifact_id".to_string(), json!(target));
            } else if comp == "table" {
                if !target.is_empty() {
                    if let Some((fig_part, tbl_part)) = target.split_once('.') {
                        if !fig_part.is_empty() {
                            props.insert("figure".to_string(), json!(fig_part));
                            ref_entry.insert("figure".to_string(), json!(fig_part));
                            self.push_fig_unique(fig_part);
                        }
                        if !tbl_part.is_empty() {
                            props.insert("table".to_string(), json!(tbl_part));
                            ref_entry.insert("table".to_string(), json!(tbl_part));
                        }
                    } else {
                        props.insert("figure".to_string(), json!(target));
                        ref_entry.insert("figure".to_string(), json!(target));
                        self.push_fig_unique(target);
                    }
                }
            } else if comp == "figure" {
                if !target.is_empty() {
                    props.insert("figure".to_string(), json!(target));
                    ref_entry.insert("figure".to_string(), json!(target));
                    self.push_fig_unique(target);
                }
            } else if matches!(comp, "inspector" | "epistemic" | "comments" | "source") {
                if !target.is_empty() && target != "active" {
                    props.insert("figure".to_string(), json!(target));
                    ref_entry.insert("figure".to_string(), json!(target));
                    self.push_fig_unique(target);
                }
            } else if !target.is_empty() {
                props.insert("target".to_string(), json!(target));
                ref_entry.insert("target".to_string(), json!(target));
            }

            self.views.push(Value::Object(ref_entry));
            let mut out = Map::new();
            out.insert("op".to_string(), json!("view"));
            out.insert("component".to_string(), json!(comp));
            if let Some(f) = props.get("figure").cloned() {
                out.insert("figure".to_string(), f);
            }
            if let Some(t) = props.get("table").cloned() {
                out.insert("table".to_string(), t);
            }
            if let Some(a) = props.get("artifact_id").cloned() {
                out.insert("artifact_id".to_string(), a);
            }
            out.insert("props".to_string(), Value::Object(props));
            return Ok(Value::Object(out));
        }

        let low = tok.to_ascii_lowercase();
        if is_bare_view_keyword(&low) {
            let comp = map_view_alias(&low).unwrap();
            self.has_composable = true;
            self.views.push(json!({ "component": comp }));
            return Ok(json!({ "op": "view", "component": comp, "props": {} }));
        }

        self.push_fig_unique(tok);
        self.views.push(json!({ "component": "figure", "figure": tok }));
        Ok(json!({ "op": "leaf", "figure": tok }))
    }

    fn parse_atom(&mut self) -> Result<Value, String> {
        let tok = self.peek().map(|s| s.to_string());
        match tok.as_deref() {
            Some("(") => {
                self.consume(Some("("))?;
                let node = self.parse_col()?;
                self.consume(Some(")"))?;
                Ok(node)
            }
            Some("[") => {
                self.consume(Some("["))?;
                self.has_composable = true;
                let mut tab_items = Vec::new();
                let mut active_idx = 0usize;
                loop {
                    let mut is_active = false;
                    if self.peek() == Some("*") {
                        self.consume(Some("*"))?;
                        is_active = true;
                    }
                    let t = self.peek();
                    if t.is_none()
                        || matches!(t, Some("]" | "," | "(" | ")" | "[" | "|" | "/"))
                        || t.map(|s| s.starts_with('@')).unwrap_or(false)
                    {
                        return Err(format!("Expected view element inside tab group, got {t:?}."));
                    }
                    let raw_tok = self.consume(None)?;
                    let item = self.parse_view_token(&raw_tok)?;
                    if is_active {
                        active_idx = tab_items.len();
                    }
                    tab_items.push(item);
                    if self.peek() == Some(",") {
                        self.consume(Some(","))?;
                        continue;
                    }
                    break;
                }
                self.consume(Some("]"))?;
                if tab_items.is_empty() {
                    return Err("Tab group `[]` cannot be empty.".to_string());
                }
                Ok(json!({ "op": "tabs", "children": tab_items, "active": active_idx }))
            }
            None => Err("Unexpected operator None in layout expression.".to_string()),
            Some(op) if matches!(op, ")" | "]" | "," | "|" | "/" | "*") || op.starts_with('@') => {
                Err(format!("Unexpected operator {op:?} in layout expression."))
            }
            Some(_) => {
                let raw_tok = self.consume(None)?;
                self.parse_view_token(&raw_tok)
            }
        }
    }
}

pub fn parse_layout_algebra(expr: &str) -> Value {
    let raw = expr.trim();
    if raw.is_empty() {
        return json!({"ok": false, "error": "Empty layout expression.", "figures": [], "views": []});
    }
    let tokens = match tokenize_layout(raw) {
        Ok(t) => t,
        Err(err) => return json!({"ok": false, "error": err, "figures": [], "views": []}),
    };
    let mut parser = Parser {
        tokens,
        idx: 0,
        figs: Vec::new(),
        views: Vec::new(),
        has_composable: false,
    };
    match parser.parse_col() {
        Ok(ast) => {
            if parser.idx != parser.tokens.len() {
                let trailing = &parser.tokens[parser.idx];
                return json!({
                    "ok": false,
                    "error": format!("Trailing token {trailing:?} in layout expression."),
                    "figures": [],
                    "views": []
                });
            }
            json!({
                "ok": true,
                "ast": ast,
                "figures": parser.figs,
                "views": parser.views,
                "has_composable_views": parser.has_composable
            })
        }
        Err(err) => json!({"ok": false, "error": err, "figures": [], "views": []}),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_layout_algebra() {
        let res = parse_layout_algebra("figure:sp4@0.65 | [inspector, *table:sp4.raw, graph]@0.35");
        assert_eq!(res["ok"], true);
        assert_eq!(res["has_composable_views"], true);
        assert_eq!(res["figures"], json!(["sp4"]));
        assert_eq!(res["ast"]["op"], "row");
        assert_eq!(res["ast"]["children"][1]["active"], 1);
    }
}
