import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const source = ["icons", "references"].map(name =>
  readFileSync(new URL("../src/" + name + ".js", import.meta.url), "utf8")
).join("\n");
const refs = new Function(source + "\nreturn GlossReferences;")();

describe("Reading scientific names", () => {
  test("an editorial guide requires both its exact ID and unchanged text", () => {
    const source = "比较 S088 与 S180。";
    const g = { source, title: "哪一点更高？", objects: [["样本", ["S088", "S180"]]] };
    const spec = { record_guides: { h: g } };
    expect(refs.guide(spec, "h", source)).toBe(g);
    expect(refs.guide(spec, "other", source)).toBeNull();
    expect(refs.guide(spec, "h", source + "修订")).toBeNull();
    g.objects[0][1].push("S181");
    expect(refs.guide(spec, "h", source)).toBeNull();
  });

  test("literal text is preserved across names, quantities, lists and file paths", () => {
    const text = "假说2：曲美替尼 (1 uM) MEK1/2 和 HLA-A/B2M/TAP1，见 a.gloss:matrix_log2FC。";
    const formatted = refs.prose(text);
    expect(formatted.replace(/<[^>]+>/g, "")).toBe(text);
    for (const t of ["曲美替尼", "1 uM", "MEK1/2", "HLA-A", "B2M", "TAP1"]) {
      expect(formatted).toContain('<span class="ref-name">' + t + '</span>');
    }
    expect(formatted).toContain('<code class="ref-code">a.gloss:matrix_log2FC</code>');
    expect(formatted).not.toContain('>2<');
    expect(refs.prose('<img src="untrusted"> &')).not.toContain("<img");
  });

  test("only primary names link directly and slash suffixes stay intact", () => {
    const c = { entityToMarks: { TAP1: ["p"], alias: ["p"] }, elMeta: { p: { primary_token: "TAP1" } } };
    const hits = [];
    refs.prose("TAP1 alias MEK1/2 HLA-A/B2M/TAP1", c, (s, type) => {
      hits.push([s, type]);
      return s;
    });
    expect(hits).toEqual([["TAP1", "entity"], ["HLA-A/B2M/TAP1", "list"]]);
  });

  test("use the actual comparison field or the exact legacy receipt, never guess from prose", () => {
    const q = "Compare 'B2M' in focus ['a', 'b'] (n=2) vs reference peers (n=3), expecting higher";
    expect(refs.checkFeature({ query_summary: q })).toBe("B2M");
    expect(refs.checkFeature({ compared_feature: "Y", query_summary: q })).toBe("Y");
    expect(refs.checkFeature({ query_summary: "Maybe " + q })).toBeNull();
    expect(refs.checkFeature({ observed_result: "TAP1" })).toBeNull();
  });

  test("a reference to a different capture cannot point at a current figure", () => {
    const figs = { a: { capture_id: "one" } };
    const check = { target_scope: "dir/a.gloss:matrix_log2FC", bound_capture_id: "one" };
    const matched = refs.scope(check, figs, ["other", "a"]);
    expect(matched).toMatchObject({ file: "dir/a.gloss", table: "matrix_log2FC", number: 2, mismatch: false });
    check.bound_capture_id = "old";
    expect(refs.scope(check, figs, ["a"])).toMatchObject({ number: 0, target: null, mismatch: true });
    expect(refs.scope(check, {}, [])).toMatchObject({ number: 0, target: null, mismatch: false });
  });

  test("distinguish a metric column from a row identity using the bound table", () => {
    const raw = { cols: ["gene", "log2FC"], rows: [{ gene: "TAP1", log2FC: 0 }] };
    const matrix = { cols: ["row_label", "s"], rows: [{ row_label: "B2M", s: 2 }] };
    const target = { tables: { raw, matrix }, primaryTableId: "raw" };
    expect(refs.featureKind("log2FC", { target, table: "raw" })).toBe("column");
    expect(refs.featureKind("B2M", { target, table: "matrix" })).toBe("row");
    expect(refs.featureKind("TAP1", { target, table: "matrix" })).toBeNull();
    expect(refs.featureKind("TAP1", { table: "raw" })).toBeNull();
    expect(refs.prose("查找 log2FC", target)).toContain('<code class="ref-code">log2FC</code>');
  });
});
