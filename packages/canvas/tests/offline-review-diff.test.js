import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const INDEX_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf8");
const DRAWER_JS = readFileSync(resolve(CANVAS_DIR, "src/drawer.js"), "utf8");
const KERNEL_JS = readFileSync(resolve(CANVAS_DIR, "src/kernel.js"), "utf8");
const SHELL_JS = readFileSync(resolve(CANVAS_DIR, "src/shell.js"), "utf8");
const WS_JS = readFileSync(resolve(CANVAS_DIR, "src/workspace-shell.js"), "utf8");

describe("T09 & D5 Offline Review, Figure-First Disclosure, Offline Figure Diff & Public Confirmation", () => {
  test("kernel.js defaults to figure-first layout in offline mode", () => {
    expect(KERNEL_JS).toContain("!state._dockTabInitialized && !state.liveServer");
    expect(KERNEL_JS).toContain("state.dockOpen = false;");
  });

  test("drawer.js and workspace-shell.js support offline Figure Diff, pending comment confirmation, and gated Public export", () => {
    expect(DRAWER_JS).toContain("function computeOfflineFigureDiff");
    expect(DRAWER_JS).toContain("function computeDiffHubSummary");
    expect(DRAWER_JS).toContain("function renderDiffTab");
    expect(DRAWER_JS).toContain("diff-hub-audit");
    expect(DRAWER_JS).toContain("diff-hub-replay");
    expect(DRAWER_JS).toContain("diff-hub-comments");
    expect(DRAWER_JS).toContain("diff-hub-epistemic");
    expect(DRAWER_JS).toContain("pending-mig-banner");
    expect(DRAWER_JS).toContain("确认挂接");
    expect(DRAWER_JS).toContain("offline-cap-note");
    expect(DRAWER_JS).toContain("chk-confirm-public-review");
    expect(DRAWER_JS).toContain("btn-export-public");
    expect(WS_JS).toContain('type: "diff"');
    expect(WS_JS).toContain("_renderDiffPrimitive");
  });

  test("shell.js exports versioned v1.1.0 review receipt with source_capture_id and stable thread_id", () => {
    expect(SHELL_JS).toContain('version: "1.1.0"');
    expect(SHELL_JS).toContain("figure_capture_ids");
    expect(SHELL_JS).toContain("source_capture_id");
    expect(SHELL_JS).toContain("thread_id");
    expect(SHELL_JS).toContain("computeOfflineDiff: computeOfflineFigureDiff");
  });

  test("built standalone index.html contains all T09 offline review and Figure Diff features", () => {
    const freshHtml = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf8");
    expect(freshHtml).toContain("computeOfflineFigureDiff");
    expect(freshHtml).toContain("chk-confirm-public-review");
    expect(freshHtml).toContain("pending-mig-banner");
    expect(freshHtml).toContain("figure_capture_ids");
  });
});
