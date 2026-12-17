import { describe, expect, test } from "bun:test";
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { createHash } from "node:crypto";
import { deflateRawSync } from "node:zlib";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const CHUNK_LOADER_SRC = readFileSync(resolve(CANVAS_DIR, "src/chunk-loader.js"), "utf-8");
const DATA_ADAPTER_SRC = readFileSync(resolve(CANVAS_DIR, "src/data-adapter.js"), "utf-8");
const BROWSER_FS_SRC = readFileSync(resolve(CANVAS_DIR, "src/browser-fs.js"), "utf-8");

function buildTestZip(entries) {
  // Build a real standard ZIP archive supporting both Stored (method=0) and Deflate (method=8)
  const localParts = [];
  const cdParts = [];
  let offset = 0;

  for (const ent of entries) {
    const nameBytes = new TextEncoder().encode(ent.name);
    const plain = ent.bytes instanceof Uint8Array ? ent.bytes : new TextEncoder().encode(String(ent.text || ""));
    const method = ent.deflate ? 8 : 0;
    const comp = ent.deflate ? new Uint8Array(deflateRawSync(plain)) : plain;

    const lfh = new Uint8Array(30 + nameBytes.length);
    const ldv = new DataView(lfh.buffer);
    ldv.setUint32(0, 0x04034b50, true);
    ldv.setUint16(4, 20, true);
    ldv.setUint16(8, method, true);
    ldv.setUint32(18, comp.length, true);
    ldv.setUint32(22, plain.length, true);
    ldv.setUint16(26, nameBytes.length, true);
    lfh.set(nameBytes, 30);

    const cd = new Uint8Array(46 + nameBytes.length);
    const cdv = new DataView(cd.buffer);
    cdv.setUint32(0, 0x02014b50, true);
    cdv.setUint16(4, 20, true);
    cdv.setUint16(6, 20, true);
    cdv.setUint16(10, method, true);
    cdv.setUint32(20, comp.length, true);
    cdv.setUint32(24, plain.length, true);
    cdv.setUint16(28, nameBytes.length, true);
    cdv.setUint32(42, offset, true);
    cd.set(nameBytes, 46);

    localParts.push(lfh, comp);
    cdParts.push(cd);
    offset += lfh.length + comp.length;
  }

  const cdStart = offset;
  let cdSize = 0;
  for (const p of cdParts) cdSize += p.length;

  const eocd = new Uint8Array(22);
  const edv = new DataView(eocd.buffer);
  edv.setUint32(0, 0x06054b50, true);
  edv.setUint16(8, entries.length, true);
  edv.setUint16(10, entries.length, true);
  edv.setUint32(12, cdSize, true);
  edv.setUint32(16, cdStart, true);

  const totalLen = offset + cdSize + eocd.length;
  const out = new Uint8Array(totalLen);
  let pos = 0;
  for (const p of [...localParts, ...cdParts, eocd]) {
    out.set(p, pos);
    pos += p.length;
  }
  return out.buffer;
}

function makeMockDirHandle(name, tree, writtenLog) {
  return {
    kind: "directory",
    name,
    async queryPermission() {
      return "granted";
    },
    async *values() {
      for (const [k, v] of Object.entries(tree)) {
        if (v && typeof v === "object" && !(v instanceof Uint8Array)) {
          yield makeMockDirHandle(k, v, writtenLog);
        } else {
          const raw = v instanceof Uint8Array ? v : new TextEncoder().encode(String(v));
          yield {
            kind: "file",
            name: k,
            async getFile() {
              return {
                name: k,
                size: raw.byteLength,
                async text() { return new TextDecoder().decode(raw); },
                async arrayBuffer() { return raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength); },
                slice(s, e) {
                  const sub = raw.slice(s, e);
                  return {
                    async arrayBuffer() { return sub.buffer.slice(sub.byteOffset, sub.byteOffset + sub.byteLength); },
                  };
                },
              };
            },
          };
        }
      }
    },
    async getDirectoryHandle(subName, opts) {
      if (!tree[subName]) {
        if (opts && opts.create) tree[subName] = {};
        else throw new Error("Dir not found: " + subName);
      }
      return makeMockDirHandle(subName, tree[subName], writtenLog);
    },
    async getFileHandle(fileName) {
      return {
        async createWritable() {
          let buf = "";
          return {
            async write(txt) { buf += String(txt); },
            async close() {
              tree[fileName] = buf;
              writtenLog.push({ dir: name, file: fileName, content: buf });
            },
          };
        },
      };
    },
  };
}

function evalModules(extraGlobals = {}) {
  const fn = new Function(
    "window",
    "state",
    "fetch",
    `
    ${CHUNK_LOADER_SRC}
    ${DATA_ADAPTER_SRC}
    ${BROWSER_FS_SRC}
    return { GlossChunkLoader, GlossDataAdapter, GlossBrowserFS };
    `
  );
  return fn(extraGlobals.window || {}, extraGlobals.state || {}, extraGlobals.fetch || (() => Promise.reject("no-fetch")));
}

describe("M1/M2/M4 Modular Web App, GlossDataAdapter & GlossBrowserFS", () => {
  test("GlossDataAdapter attaches X-Gloss-Token and ws param on local-engine fetches", async () => {
    const calls = [];
    const mockFetch = (url, opts) => {
      calls.push({ url, opts });
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ ok: true }) });
    };
    const { GlossDataAdapter } = evalModules({
      window: {
        __GLOSS_LOCAL_ENGINE__: { baseUrl: "", token: "tok_secret_123", wsId: "proj-abc" },
      },
      state: { wsId: "proj-abc", liveServer: true },
      fetch: mockFetch,
    });

    expect(GlossDataAdapter.getKind()).toBe("local-engine");
    expect(GlossDataAdapter.isLocalEngine()).toBe(true);
    await GlossDataAdapter.apiPostJson("/api/comments", { action: "list" });
    expect(calls.length).toBe(1);
    expect(calls[0].url).toContain("/api/comments?ws=proj-abc");
    expect(calls[0].opts.headers["X-Gloss-Token"]).toBe("tok_secret_123");
  });

  test("GlossBrowserFS unpacks .gloss.zip (Store + Deflate) and verifies Web Crypto SHA-256 manifest", async () => {
    const { GlossBrowserFS } = evalModules({ window: {} });
    const amText = JSON.stringify({ capture_id: "cap_zip_1", schema_version: "1.3.0", page: { engine: "ggplot2" } });
    const svgText = '<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="4"/></svg>';
    const sha = (s) => createHash("sha256").update(s).digest("hex");

    const mfValid = JSON.stringify({
      files: [
        { path: "asset-map.json", sha256: sha(amText) },
        { path: "scene/scene.svg", sha256: sha(svgText) },
      ],
    });

    const zipBuf = buildTestZip([
      { name: "demo.gloss/asset-map.json", text: amText, deflate: true },
      { name: "demo.gloss/scene/scene.svg", text: svgText, deflate: false },
      { name: "demo.gloss/manifest.json", text: mfValid, deflate: true },
    ]);

    const env = await GlossBrowserFS.importZipFile({
      name: "demo.gloss.zip",
      arrayBuffer: async () => zipBuf,
    });
    expect(env.primary_figure_id).toBe("demo");
    expect(env.audit_summary.manifest_valid).toBe(true);
    expect(env.audit_summary.checked_files).toBe(2);
    expect(env.bundle_files["scene/scene.svg"].text).toContain("<circle");

    // Tampered manifest must fail Web Crypto SHA-256 verification
    const mfBad = JSON.stringify({
      files: [{ path: "asset-map.json", sha256: "0".repeat(64) }],
    });
    const badZipBuf = buildTestZip([
      { name: "asset-map.json", text: amText, deflate: false },
      { name: "manifest.json", text: mfBad, deflate: false },
    ]);
    const badEnv = await GlossBrowserFS.importZipFile({
      name: "tampered.gloss.zip",
      arrayBuffer: async () => badZipBuf,
    });
    expect(badEnv.audit_summary.manifest_valid).toBe(false);
    expect(badEnv.audit_summary.gate_status).toBe("FAIL");
  });

  test("reports absent manifest digests and leaves unverified files ungraded", async () => {
    const { GlossBrowserFS } = evalModules({ window: {} });
    const entries = [
      { name: "asset-map.json", text: "{}" },
      { name: "scene/scene.svg", text: "<svg/>" },
    ];
    const file = { name: "figure.gloss.zip", arrayBuffer: async () => buildTestZip(entries) };
    const bare = await GlossBrowserFS.importZipFile(file);
    expect(bare.audit_summary.manifest_valid).toBeNull();
    expect(bare.audit_summary.gate_status).toBeNull();
    entries.push({ name: "manifest.json", text: JSON.stringify({ files: [{ path: "asset-map.json" }] }) });
    const incomplete = await GlossBrowserFS.importZipFile(file);
    expect(incomplete.audit_summary.gate_status).toBe("FAIL");
    expect(incomplete.audit_summary.findings[0].code).toBe("missing_sha256");
  });

  test("GlossBrowserFS mounts multi-figure project dir, reads binary range, writes .gloss.work/, and blocks .gloss/ writes", async () => {
    const { GlossBrowserFS } = evalModules({ window: {} });
    const binPayload = new Uint8Array([10, 20, 30, 40, 50, 60, 70, 80]);
    const writtenLog = [];
    const tree = {
      "fig1.gloss": {
        "asset-map.json": JSON.stringify({ capture_id: "c1", page: { engine: "ggplot2" } }),
        "scene": { "scene.svg": "<svg/>" },
        "tables": { "raw.csv": "id,val\nA,1\n", "sparse_expr.bin": binPayload },
      },
      "fig1.gloss.view": {
        "outputs": { "nature_cb.svg": "<svg data-view='cb'/>" },
        "receipts": { "nature_cb.receipt.json": JSON.stringify({ ok: true, gate_status: "PASS" }) },
      },
      "fig1.gloss.work": {
        "comments.json": JSON.stringify({ comments: [{ comment_id: "CM1", body: "Check outlier" }] }),
        "workspace.json": JSON.stringify({ source_capture_id: "c1" }),
        "agent_inbox.json": JSON.stringify({ requests: [{ request_id: "REQ1", entities: ["A"] }] }),
        "evidence.json": JSON.stringify({ items: [{ evidence_id: "EV1", anchors: { focus_id: "F1" } }] }),
        "focus.json": JSON.stringify({ probes: [{ focus_id: "F1", entities: { gene: { values: ["A"] } } }] }),
        "canvas_edits.json": JSON.stringify({ edit_doc: { activeViewId: "nature_cb" } }),
      },
      "fig2.gloss": {
        "asset-map.json": JSON.stringify({ capture_id: "c2", page: { engine: "ComplexHeatmap" } }),
        "scene": { "scene.svg": "<svg/>" },
      },
    };
    const rootHandle = makeMockDirHandle("my_study", tree, writtenLog);
    const env = await GlossBrowserFS.mountDirectoryHandle(rootHandle);

    expect(env.browser_fs).toBe(true);
    expect(env.browser_fs_writable).toBe(true);
    expect(Object.keys(env.project_crystals).sort()).toEqual(["fig1", "fig2"]);
    expect(env.views.nature_cb.svg).toContain("data-view='cb'");
    expect(env.workspace.comments.length).toBe(1);
    expect(env.workspace.workspace.source_capture_id).toBe("c1");
    expect(env.workspace.agent_inbox[0].entities).toEqual(["A"]);
    expect(env.workspace.evidence[0].anchors.focus_id).toBe(env.workspace.focus[0].focus_id);
    expect(env.workspace.canvas_edits.activeViewId).toBe("nature_cb");

    // Zero-copy binary Range read on sparse_expr.bin
    const slicedAb = await GlossBrowserFS.readBinaryRange("fig1", "tables/sparse_expr.bin", 2, 5);
    expect(Array.from(new Uint8Array(slicedAb))).toEqual([30, 40, 50, 60]);
    expect(env.audit_summary.gate_status).toBeNull();
    const portable = structuredClone(env);
    await GlossBrowserFS.inlineArchiveBinaries(portable);
    expect(portable.bundle_files["tables/sparse_expr.bin"].base64).toEqual(Buffer.from(binPayload).toString("base64"));
    expect(env.bundle_files["tables/sparse_expr.bin"].remote_stream).toBe(true);

    // In-place write to .gloss.work/ succeeds
    const wr = await GlossBrowserFS.writeWorkJson("fig1", "canvas_edits.json", { activeViewId: "nature_cb" });
    expect(wr.ok).toBe(true);
    expect(wr.path).toBe("fig1.gloss.work/canvas_edits.json");
    expect(writtenLog.some((x) => x.file === "canvas_edits.json")).toBe(true);

    // Attempting path traversal or writing into .gloss/ MUST throw!
    let blocked = false;
    try {
      await GlossBrowserFS.writeWorkJson("fig1", "../fig1.gloss/asset-map.json", { evil: true });
    } catch (e) {
      blocked = String(e).includes("ERR_MUTATE_READONLY_CRYSTAL");
    }
    expect(blocked).toBe(true);
  });

  test("built modular Web App & capability-shaken single-file artifacts satisfy size & PWA gates", () => {
    const webappDir = existsSync(resolve(CANVAS_DIR, "dist/webapp/index.html"))
      ? resolve(CANVAS_DIR, "dist/webapp")
      : resolve(CANVAS_DIR, "../engine/src/gloss_tools/_webapp");
    const tplDir = existsSync(resolve(CANVAS_DIR, "dist/templates/canvas-lite.html"))
      ? resolve(CANVAS_DIR, "dist/templates")
      : resolve(CANVAS_DIR, "../engine/src/gloss_tools/_assets/templates");
    expect(existsSync(resolve(webappDir, "index.html"))).toBe(true);
    expect(existsSync(resolve(webappDir, "sw.js"))).toBe(true);
    expect(existsSync(resolve(webappDir, "manifest.webmanifest"))).toBe(true);
    expect(existsSync(resolve(webappDir, "assets/worker-compute.js"))).toBe(true);
    expect(existsSync(resolve(webappDir, "assets/chunks/vendor-ag-grid.js"))).toBe(true);
    expect(existsSync(resolve(tplDir, "canvas-lite.html"))).toBe(true);

    const liteSize = readFileSync(resolve(tplDir, "canvas-lite.html"), "utf-8").length;
    const fullSize = readFileSync(resolve(tplDir, "canvas-full.html"), "utf-8").length;
    expect(liteSize).toBeLessThan(480_000);
    expect(liteSize).toBeLessThan(fullSize * 0.30);

    const waIndex = readFileSync(resolve(webappDir, "index.html"), "utf-8");
    expect(waIndex).toContain('rel="manifest"');
    expect(waIndex).toContain("__GLOSS_WEBAPP_CONFIG__");
    expect(waIndex).toContain("assets/vendor-core.js");
    expect(waIndex).not.toContain("ag-grid-community");
  });
});
