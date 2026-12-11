import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const BUILT_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf-8");
const MOTION_SRC = readFileSync(resolve(CANVAS_DIR, "src/motion.js"), "utf-8");

// Evaluate GlossMotion in isolation to unit-test pure algorithms (e.g., per-digit odometer diffing)
const loadMotionModule = () => {
  const fn = new Function("escHtml", "window", "document", `${MOTION_SRC}\nreturn GlossMotion;`);
  return fn((s) => String(s), {}, {});
};

describe("@gloss-tools/canvas modern toolchain & motion primitives", () => {
  test("built index.html embeds tree-shaken motion + floating-ui vendor and required UX markers", () => {
    expect(BUILT_HTML).toContain('id="gloss-crystal-payload"');
    expect(BUILT_HTML).toContain("__glossVendor");
    expect(BUILT_HTML).toContain("updateTableResultsDom");
    expect(BUILT_HTML).toContain("GlossMotion");
    expect(BUILT_HTML).toContain("hold-confirm-btn");
    expect(BUILT_HTML).toContain("drag-ghost-slot");
    // Banned ops-console jargon remains 100% absent
    for (const banned of ["认识论账本", "受契约签核视图", "对象空间持久化产物", "撤销直接操纵"]) {
      expect(BUILT_HTML).not.toContain(banned);
    }
  });

  test("per-digit odometer rolls ONLY changed digits and locks unchanged digits", () => {
    const gm = loadMotionModule();

    const up = gm.computeOdometerDiff("100%", "125%");
    expect(up.map((c) => c.ch).join("")).toBe("125%");
    expect(up[0].roll).toBeNull();     // '1' unchanged -> locked
    expect(up[1].roll).toBe("up");     // '0' -> '2' rolls up
    expect(up[2].roll).toBe("up");     // '0' -> '5' rolls up
    expect(up[3].roll).toBeNull();     // '%' non-digit -> locked

    const down = gm.computeOdometerDiff("命中 12 / 48", "命中 9 / 48");
    const rolled = down.filter((c) => c.roll !== null);
    expect(rolled.length).toBe(1);
    expect(rolled[0]).toEqual({ ch: "9", roll: "down" });
  });
});
