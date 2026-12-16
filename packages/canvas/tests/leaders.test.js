import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const source = readFileSync(resolve(import.meta.dir, "../src/leaders.js"), "utf8");
const { leaderEnd, leaderLabelIndex } = new Function(source + "\nreturn { leaderEnd, leaderLabelIndex };")();

describe("source-bound label connectors", () => {
  test("ETV4 and CD274 preserve the point-side endpoint even when drawn in reverse", () => {
    expect(leaderLabelIndex([527.59, 95.92, 529.46, 95.67], [536.51, 94.724])).toBe(0);
    expect(leaderLabelIndex([522.4, 113.75, 510.85, 118.81], [528.918, 110.9])).toBe(2);
    expect(leaderLabelIndex([522.4, 113.75, 518, 115, 510.85, 118.81], [528.918, 110.9])).toBe(4);
  });

  test("the label end attaches outside the current box from any direction", () => {
    const box = [10, 12, 40, 20];
    expect(leaderEnd([100, 16], box, 2)).toEqual([42, 16]);
    expect(leaderEnd([0, 16], box, 2)).toEqual([8, 16]);
    expect(leaderEnd([25, 0], box, 2)).toEqual([25, 10]);
    expect(leaderEnd([25, 80], box, 2)).toEqual([25, 22]);
  });

  test("short leaders never flip direction or overshoot a close anchor", () => {
    const box = [10, 12, 40, 20];
    const [x] = leaderEnd([41, 16], box, 8);
    expect(x).toBeGreaterThan(40);
    expect(x).toBeLessThan(41);
    expect(leaderEnd([25, 16], box, 3)).toBeNull();
  });
});
