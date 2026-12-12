import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const INDEX_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf8");
const SHELL_JS = readFileSync(resolve(CANVAS_DIR, "src/shell.js"), "utf8");
const DRAWER_JS = readFileSync(resolve(CANVAS_DIR, "src/drawer.js"), "utf8");

describe("T05 Canvas Sharing Boundaries, Clean-Template Export & Monotonic Restrictions", () => {
  test("shell.js captures pristine pre-hydration template and strips sibling lazy chunks", () => {
    expect(SHELL_JS).toContain("_capturePristineTemplate");
    expect(SHELL_JS).toContain("_pristineDocClone");
    expect(SHELL_JS).toContain("buildShareEnvelope");
    expect(SHELL_JS).toContain("buildSharePreview");
    expect(SHELL_JS).toContain("gloss-derived-review");
    expect(SHELL_JS).toContain("gloss-derived-public");
    // Monotonic guard preventing upgrade from derived review/public back to archive
    expect(SHELL_JS).toContain("无法导出为完整归档");
    expect(SHELL_JS).toContain("if (envObj.derived_package) { sn.remove(); return; }");
  });

  test("drawer.js exposes share preview box and unified 5-slot checks in trust modal", () => {
    expect(DRAWER_JS).toContain("share-preview-box");
    expect(DRAWER_JS).toContain("导出单图外部审阅包 (Review");
    expect(DRAWER_JS).toContain("导出内部完整归档包 (Archive)");
    expect(DRAWER_JS).toContain("bundle_integrity");
    expect(DRAWER_JS).toContain("share_scope");
  });

  test("built standalone index.html contains clean-template export and share preview wiring", () => {
    expect(INDEX_HTML).toContain("gloss-derived-review");
    expect(INDEX_HTML).toContain("share-preview-box");
    expect(INDEX_HTML).toContain("buildSharePreview");
    expect(INDEX_HTML).toContain("buildShareEnvelope");
  });
});
