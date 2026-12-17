  /* ===== ZERO-UPLOAD BROWSER LOCAL FS & .GLOSS.ZIP ADAPTER (`GlossBrowserFS`) =====
   * Enables the hosted zero-upload Web App (PWA) to mount entire local project directories
   * via the File System Access API (`showDirectoryPicker`) or `.gloss.zip` archives, read
   * `.csv.gz` and binary `sparse_*.bin` slices without Base64 bloat, run native Web Crypto
   * SHA-256 manifest verification, and save edits/comments in-place back to `.gloss.work/`
   * while strictly enforcing read-only immutability on every `<fig>.gloss/` source crystal.
   */

  var GlossBrowserFS = (function () {
    var _rootDirHandle = null;
    var _canWrite = false;
    var _figureHandles = {};     // { figId: { kind: "dir"|"zip", dirHandle?, workDirName, viewDirName, binaryFiles: {rel: File|Uint8Array} } }
    var _worker = null;
    var _workerSeq = 0;
    var _workerPending = {};

    var TEXT_EXT_RE = /\.(json|svg|csv|md|txt|r|rmd|qmd|py|yaml|yml|html|htm|css|js)$/i;

    function isDirectoryPickerSupported() {
      return typeof window !== "undefined" && typeof window.showDirectoryPicker === "function";
    }

    function canWrite() {
      return Boolean(_rootDirHandle && _canWrite);
    }

    function _getComputeWorker() {
      if (_worker) return _worker;
      var cfg = (typeof window !== "undefined" && window.__GLOSS_WEBAPP_CONFIG__) || null;
      if (!cfg || !cfg.workerUrl || typeof Worker === "undefined") return null;
      try {
        _worker = new Worker(cfg.workerUrl);
        _worker.onmessage = function (ev) {
          var d = ev.data || {};
          var cb = _workerPending[d.id];
          if (cb) {
            delete _workerPending[d.id];
            if (d.error) cb.reject(new Error(d.error));
            else cb.resolve(d.result);
          }
        };
        _worker.onerror = function () {
          Object.keys(_workerPending).forEach(function (id) { _workerPending[id].reject(new Error("Worker unavailable")); });
          _workerPending = {};
          _worker = null;
        };
        return _worker;
      } catch (e) {
        return null;
      }
    }

    function _callWorker(cmd, payload) {
      var w = _getComputeWorker();
      if (!w) return Promise.reject(new Error("Worker unavailable"));
      var id = ++_workerSeq;
      return new Promise(function (resolve, reject) {
        _workerPending[id] = { resolve: resolve, reject: reject };
        w.postMessage({ id: id, cmd: cmd, payload: payload });
      });
    }

    function _bytesToHex(buf) {
      var arr = new Uint8Array(buf);
      var out = "";
      for (var i = 0; i < arr.length; i++) {
        var h = arr[i].toString(16);
        out += h.length === 1 ? ("0" + h) : h;
      }
      return out;
    }

    function sha256Bytes(uint8OrBuf) {
      var bytes = uint8OrBuf instanceof Uint8Array ? uint8OrBuf : new Uint8Array(uint8OrBuf);
      if (typeof crypto !== "undefined" && crypto.subtle && crypto.subtle.digest) {
        return crypto.subtle.digest("SHA-256", bytes).then(_bytesToHex);
      }
      return Promise.reject(new Error("Web Crypto subtle.digest unavailable in this context"));
    }

    function verifyManifestBytes(manifestObj, rawBytesByRel) {
      var entries = (manifestObj && Array.isArray(manifestObj.files)) ? manifestObj.files : [];
      if (!entries.length) {
        return Promise.resolve({ ok: true, valid: true, checked_files: 0, mismatches: [], engine: "web-crypto" });
      }
      var workerItems = [];
      var missing = [];
      entries.forEach(function (ent) {
        var rel = String(ent.path || "");
        var raw = rawBytesByRel[rel];
        if (!ent.sha256) {
          missing.push({ path: rel, reason: "missing_sha256" });
        } else if (!raw) {
          missing.push({ path: rel, reason: "missing_file" });
        } else {
          workerItems.push({ path: rel, expected: ent.sha256 || "", bytes: raw });
        }
      });

      function runDirect() {
        return Promise.all(workerItems.map(function (it) {
          return sha256Bytes(it.bytes).then(function (actual) {
            if (it.expected && actual !== it.expected) {
              return { path: it.path, reason: "sha256_mismatch", expected: it.expected, actual: actual };
            }
            return null;
          });
        })).then(function (res) {
          var mm = missing.concat(res.filter(Boolean));
          return {
            ok: mm.length === 0,
            valid: mm.length === 0,
            checked_files: entries.length,
            mismatches: mm,
            engine: "web-crypto",
          };
        });
      }

      return _callWorker("sha256_verify", { items: workerItems })
        .then(function (wres) {
          var mm = missing.concat((wres && wres.mismatches) || []);
          return {
            ok: mm.length === 0,
            valid: mm.length === 0,
            checked_files: entries.length,
            mismatches: mm,
            engine: "web-worker-crypto",
          };
        })
        .catch(runDirect);
    }

    function _gunzipUint8(u8) {
      if (typeof DecompressionStream === "undefined") {
        return Promise.reject(new Error("DecompressionStream('gzip') not supported"));
      }
      var ds = new DecompressionStream("gzip");
      var writer = ds.writable.getWriter();
      writer.write(u8);
      writer.close();
      return new Response(ds.readable).arrayBuffer().then(function (ab) { return new Uint8Array(ab); });
    }

    function _inflateRawUint8(u8) {
      if (typeof DecompressionStream === "undefined") {
        return Promise.reject(new Error("DecompressionStream('deflate-raw') not supported"));
      }
      var ds = new DecompressionStream("deflate-raw");
      var writer = ds.writable.getWriter();
      writer.write(u8);
      writer.close();
      return new Response(ds.readable).arrayBuffer().then(function (ab) { return new Uint8Array(ab); });
    }

    function _u8ToBase64(u8) {
      var chunks = [];
      var step = 0x8000;
      for (var i = 0; i < u8.length; i += step) {
        chunks.push(String.fromCharCode.apply(null, u8.subarray(i, i + step)));
      }
      return btoa(chunks.join(""));
    }

    function _u8ToText(u8) {
      return new TextDecoder("utf-8").decode(u8);
    }

    /* Zero-dependency ZIP archive reader (Store=0 & Deflate=8) for `.gloss.zip` */
    function parseZipArchive(arrayBuffer) {
      var u8 = new Uint8Array(arrayBuffer);
      var dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
      // Locate End of Central Directory record (0x06054b50)
      var eocdOff = -1;
      for (var p = u8.length - 22; p >= Math.max(0, u8.length - 65557); p--) {
        if (dv.getUint32(p, true) === 0x06054b50) { eocdOff = p; break; }
      }
      if (eocdOff < 0) return Promise.reject(new Error("Invalid ZIP archive (missing EOCD)"));
      var totalEntries = dv.getUint16(eocdOff + 10, true);
      var cdOffset = dv.getUint32(eocdOff + 16, true);

      var tasks = [];
      var cur = cdOffset;
      for (var idx = 0; idx < totalEntries; idx++) {
        if (cur + 46 > u8.length || dv.getUint32(cur, true) !== 0x02014b50) break;
        var method = dv.getUint16(cur + 10, true);
        var compSize = dv.getUint32(cur + 20, true);
        var nameLen = dv.getUint16(cur + 28, true);
        var extraLen = dv.getUint16(cur + 30, true);
        var commentLen = dv.getUint16(cur + 32, true);
        var lfhOff = dv.getUint32(cur + 42, true);
        var nameBytes = u8.subarray(cur + 46, cur + 46 + nameLen);
        var entryName = _u8ToText(nameBytes).replace(/^\/+/, "");
        cur += 46 + nameLen + extraLen + commentLen;

        if (!entryName || entryName.slice(-1) === "/") continue;
        if (lfhOff + 30 > u8.length || dv.getUint32(lfhOff, true) !== 0x04034b50) continue;
        var lNameLen = dv.getUint16(lfhOff + 26, true);
        var lExtraLen = dv.getUint16(lfhOff + 28, true);
        var dataStart = lfhOff + 30 + lNameLen + lExtraLen;
        var slice = u8.subarray(dataStart, dataStart + compSize);

        (function (nm, mth, rawSlice) {
          if (mth === 0) {
            tasks.push(Promise.resolve([nm, new Uint8Array(rawSlice)]));
          } else if (mth === 8) {
            tasks.push(_inflateRawUint8(rawSlice).then(function (plain) { return [nm, plain]; }));
          }
        })(entryName, method, slice);
      }

      return Promise.all(tasks).then(function (pairs) {
        var out = {};
        pairs.forEach(function (kv) { out[kv[0]] = kv[1]; });
        return out;
      });
    }

    function _hydrateFilesMapToBundle(relBytesMap, figId) {
      var bundleFiles = {};
      var binaryFiles = {};
      var keys = Object.keys(relBytesMap).sort();
      var gzTasks = [];

      keys.forEach(function (rel) {
        var raw = relBytesMap[rel];
        if (!raw) return;
        if (/\.csv\.gz$/i.test(rel)) {
          var plainRel = rel.slice(0, -3);
          gzTasks.push(
            _gunzipUint8(raw).then(function (plain) {
              bundleFiles[plainRel] = { text: _u8ToText(plain) };
            }).catch(function () { throw new Error("无法解压 " + rel); })
          );
        } else if (/\.bin$/i.test(rel)) {
          binaryFiles[rel] = raw;
          bundleFiles[rel] = { remote_stream: true, binary: true, bytes: raw.byteLength };
        } else if (TEXT_EXT_RE.test(rel)) {
          bundleFiles[rel] = { text: _u8ToText(raw) };
        } else {
          binaryFiles[rel] = raw;
          bundleFiles[rel] = { base64: _u8ToBase64(raw) };
        }
      });

      return Promise.all(gzTasks).then(function () {
        var am = {};
        try { am = JSON.parse((bundleFiles["asset-map.json"] && bundleFiles["asset-map.json"].text) || "{}"); } catch (e) {}
        var mf = null;
        try { mf = bundleFiles["manifest.json"] && bundleFiles["manifest.json"].text ? JSON.parse(bundleFiles["manifest.json"].text) : null; } catch (e) {}
        var verifyP = mf ? verifyManifestBytes(mf, relBytesMap) : Promise.resolve({ ok: true, valid: true, checked_files: 0, mismatches: [], engine: "none" });
        return verifyP.then(function (ver) {
          return {
            bundleFiles: bundleFiles,
            binaryFiles: binaryFiles,
            assetMap: am,
            manifestCheck: ver,
          };
        });
      });
    }

    function fileAudit(check) {
      var ran = check.checked_files > 0;
      return {
        ok: ran && check.valid,
        files_only: true,
        gate_status: ran ? (check.valid ? "PASS" : "FAIL") : null,
        manifest_valid: ran ? check.valid : null,
        checked_files: check.checked_files,
        findings: (check.mismatches || []).map(function (m) {
          return Object.assign({}, m, { code: m.reason, severity: "FAIL", message: "文件校验失败 · " + m.path });
        }),
        claim_results: [],
      };
    }

    function unmount() {
      _figureHandles = {};
      _rootDirHandle = null;
      _canWrite = false;
    }

    function importZipFile(file, detached) {
      var baseName = String((file && file.name) || "crystal.gloss.zip").replace(/\.gloss\.zip$/i, "").replace(/\.zip$/i, "");
      return file.arrayBuffer()
        .then(parseZipArchive)
        .then(function (entries) {
          var names = Object.keys(entries);
          // Strip optional single top-level `<fig>.gloss/` folder prefix inside zip
          var hasRootAssetMap = Boolean(entries["asset-map.json"]);
          var normalized = {};
          if (!hasRootAssetMap) {
            var roots = names.filter(function (n) { return /(^|\/)asset-map\.json$/.test(n); });
            if (roots.length > 1) throw new Error("压缩包包含多张图，请解压后打开项目文件夹");
            var amKey = roots[0];
            var prefix = amKey ? amKey.slice(0, amKey.length - "asset-map.json".length) : "";
            if (prefix) {
              var pBase = prefix.replace(/\/+$/, "").split("/").pop().replace(/\.gloss$/i, "");
              if (pBase) baseName = pBase;
            }
            names.forEach(function (n) {
              if (!prefix || n.indexOf(prefix) === 0) {
                var rel = prefix ? n.slice(prefix.length) : n;
                if (rel) normalized[rel] = entries[n];
              }
            });
          } else {
            normalized = entries;
          }
          if (!normalized["asset-map.json"]) {
            throw new Error("ZIP 压缩包中未找到 asset-map.json");
          }
          return _hydrateFilesMapToBundle(normalized, baseName).then(function (res) {
            if (detached) {
              Object.keys(res.binaryFiles).forEach(function (rel) {
                if (res.bundleFiles[rel].binary) res.bundleFiles[rel] = { base64: _u8ToBase64(res.binaryFiles[rel]) };
              });
            } else if (res.bundleFiles["scene/scene.svg"] || res.bundleFiles["assets/original.svg"]) {
              unmount();
              _figureHandles[baseName] = { kind: "zip", binaryFiles: res.binaryFiles };
              if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.setBrowserFsHandle) {
                GlossDataAdapter.setBrowserFsHandle({ kind: "zip", figureId: baseName });
              }
            }
            return {
              format: "gloss-living-crystal",
              share_mode: "archive",
              primary_figure_id: baseName,
              capture_id: res.assetMap.capture_id || "",
              schema_version: res.assetMap.schema_version || "1.3.0",
              bundle_files: res.bundleFiles,
              views: {},
              artifacts: { items: [], contents: {} },
              workspace: {},
              audit_summary: fileAudit(res.manifestCheck),
            };
          });
        });
    }

    function _readAllDirFiles(dirHandle, prefix, outMap) {
      var tasks = [];
      return (async function () {
        for await (var entry of dirHandle.values()) {
          const rel = prefix ? (prefix + "/" + entry.name) : entry.name;
          if (entry.kind === "file") {
            tasks.push(entry.getFile().then(function (f) { outMap[rel] = f; }));
          } else if (entry.kind === "directory") {
            tasks.push(_readAllDirFiles(entry, rel, outMap));
          }
        }
        await Promise.all(tasks);
        return outMap;
      })();
    }

    function _readCrystalFromDirHandle(figDirHandle, workDirHandle, viewDirHandle, figId, handles) {
      var fileObjs = {};
      return _readAllDirFiles(figDirHandle, "", fileObjs).then(function () {
        var relBytes = {};
        var binaryFileHandles = {};
        var readTasks = Object.keys(fileObjs).map(function (rel) {
          var f = fileObjs[rel];
          if (/\.bin$/i.test(rel)) {
            binaryFileHandles[rel] = f;
            if (!fileObjs["manifest.json"]) { relBytes[rel] = new Uint8Array(0); return Promise.resolve(); }
          }
          return f.arrayBuffer().then(function (ab) { relBytes[rel] = new Uint8Array(ab); });
        });
        return Promise.all(readTasks).then(function () {
          return _hydrateFilesMapToBundle(relBytes, figId);
        }).then(function (res) {
          if (!res.bundleFiles["scene/scene.svg"] && !res.bundleFiles["assets/original.svg"]) {
            throw new Error(figId + " 缺少 SVG 图表文件");
          }
          // Restore zero-copy File handles for `.bin` files
          Object.keys(binaryFileHandles).forEach(function (rel) {
            res.binaryFiles[rel] = binaryFileHandles[rel];
            res.bundleFiles[rel] = { remote_stream: true, binary: true, bytes: binaryFileHandles[rel].size };
          });
          var viewsP = viewDirHandle ? _readViewsFromDir(viewDirHandle) : Promise.resolve({});
          var workP = workDirHandle ? _readWorkFromDir(workDirHandle) : Promise.resolve({ workspace: {}, artifacts: { items: [], contents: {} } });
          return Promise.all([viewsP, workP]).then(function (vw) {
            handles[figId] = {
              kind: "dir",
              dirHandle: figDirHandle,
              workDirName: figId + ".gloss.work",
              viewDirName: figId + ".gloss.view",
              binaryFiles: res.binaryFiles,
            };
            return {
              figure_id: figId,
              title: figId,
              capture_id: res.assetMap.capture_id || "",
              parent_capture_id: res.assetMap.parent_capture_id || null,
              schema_version: res.assetMap.schema_version || "1.3.0",
              engine: (res.assetMap.page && res.assetMap.page.engine) || "gloss",
              bundle_files: res.bundleFiles,
              views: vw[0],
              workspace: vw[1].workspace,
              artifacts: vw[1].artifacts,
              audit_summary: fileAudit(res.manifestCheck),
            };
          });
        });
      });
    }

    function _readViewsFromDir(viewDirHandle) {
      var files = {};
      return _readAllDirFiles(viewDirHandle, "", files).then(function () {
        var views = {};
        var svgKeys = Object.keys(files).filter(function (k) { return /^outputs\/[^/]+\.svg$/i.test(k); });
        return Promise.all(svgKeys.map(function (sk) {
          var vid = sk.slice("outputs/".length, -4);
          var recF = files["receipts/" + vid + ".receipt.json"];
          var specF = files["specs/" + vid + ".json"];
          return Promise.all([
            files[sk].text(),
            recF ? recF.text().then(JSON.parse).catch(function () { return null; }) : Promise.resolve(null),
            specF ? specF.text().then(JSON.parse).catch(function () { return null; }) : Promise.resolve(null),
          ]).then(function (arr) {
            views[vid] = { view_id: vid, svg: arr[0], receipt: arr[1], spec: arr[2] };
          });
        })).then(function () { return views; });
      }).catch(function () { return {}; });
    }

    function _readWorkFromDir(workDirHandle) {
      var files = {};
      return _readAllDirFiles(workDirHandle, "", files).then(function () {
        var ws = {};
        var jsonFields = {
          "comments.json": "comments",
          "agent_inbox.json": "agent_inbox",
          "workspace.json": "workspace",
          "canvas_edits.json": "canvas_edits",
          "evidence.json": "evidence",
          "hypotheses.json": "hypotheses",
          "decisions.json": "decisions",
          "focus.json": "focus",
          "accretions.json": "accretions",
        };
        var tasks = Object.keys(jsonFields).map(function (fname) {
          if (!files[fname]) return Promise.resolve();
          return files[fname].text().then(function (t) {
            var parsed = JSON.parse(t);
            var key = jsonFields[fname];
            if (key === "canvas_edits") ws[key] = parsed.edit_doc || parsed;
            else if (key === "accretions") ws[key] = parsed;
            else if (key === "workspace") ws[key] = { source_capture_id: parsed.source_capture_id };
            else ws[key] = [parsed, parsed[key], parsed.items, parsed.requests, parsed.probes].find(Array.isArray) || [];
          }).catch(function () {});
        });
        var arts = { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} };
        if (files["artifacts/manifest.json"]) {
          tasks.push(
            files["artifacts/manifest.json"].text().then(function (t) {
              var mf = JSON.parse(t);
              arts.items = Array.isArray(mf.items) ? mf.items : [];
              arts.count = arts.items.length;
              return Promise.all(arts.items.map(function (it) {
                var rel = "artifacts/" + (it.filename || (it.artifact_id + ".html"));
                if (!files[rel]) return Promise.resolve();
                return files[rel].text().then(function (ct) { arts.contents[it.artifact_id] = ct; }).catch(function () {});
              }));
            }).catch(function () {})
          );
        }
        return Promise.all(tasks).then(function () { return { workspace: ws, artifacts: arts }; });
      }).catch(function () { return { workspace: {}, artifacts: { items: [], contents: {} } }; });
    }

    /* Hard guardrail: in-place write-back ONLY allowed under `<figId>.gloss.work/`, NEVER `<figId>.gloss/`! */
    function writeWorkJson(figId, relFileName, dataObj) {
      if (!canWrite() || !figId || !relFileName) {
        return Promise.resolve({ ok: false, readonly: true });
      }
      var cleanRel = String(relFileName).replace(/^\/+/, "");
      if (cleanRel.indexOf("..") >= 0 || /\.gloss\//i.test(cleanRel)) {
        return Promise.reject(new Error("ERR_MUTATE_READONLY_CRYSTAL: Refused write targeting read-only .gloss/"));
      }
      var workDirName = String(figId) + ".gloss.work";
      if (/\.gloss$/i.test(workDirName)) {
        return Promise.reject(new Error("ERR_MUTATE_READONLY_CRYSTAL"));
      }
      return _rootDirHandle.getDirectoryHandle(workDirName, { create: true })
        .then(function (wdir) {
          var parts = cleanRel.split("/");
          var curP = Promise.resolve(wdir);
          for (var i = 0; i < parts.length - 1; i++) {
            (function (seg) {
              curP = curP.then(function (d) { return d.getDirectoryHandle(seg, { create: true }); });
            })(parts[i]);
          }
          return curP.then(function (targetDir) {
            return targetDir.getFileHandle(parts[parts.length - 1], { create: true });
          });
        })
        .then(function (fh) { return fh.createWritable(); })
        .then(function (writable) {
          var text = JSON.stringify(dataObj, null, 2) + "\n";
          return writable.write(text).then(function () { return writable.close(); });
        })
        .then(function () {
          return { ok: true, written: true, path: workDirName + "/" + cleanRel };
        });
    }

    function readBinaryRange(figId, relPath, start, end) {
      var rec = _figureHandles[figId];
      var clean = String(relPath || "").replace(/^\/+/, "");
      var target = rec && rec.binaryFiles && rec.binaryFiles[clean];
      if (!target) return Promise.reject(new Error("Binary sidecar not found: " + clean));
      if (typeof target.slice === "function" && typeof target.arrayBuffer === "function") {
        // Native zero-copy File.slice()
        var sliced = (typeof start === "number" && typeof end === "number") ? target.slice(start, end + 1) : target;
        return sliced.arrayBuffer();
      }
      if (target instanceof Uint8Array) {
        var sub = (typeof start === "number" && typeof end === "number") ? target.slice(start, end + 1) : target;
        return Promise.resolve(sub.buffer.slice(sub.byteOffset, sub.byteOffset + sub.byteLength));
      }
      return Promise.reject(new Error("Unsupported binary backing object"));
    }

    // Materialize local binary handles only for a full archive. A portable
    // file must never depend on the sender's directory or a live stream.
    async function inlineArchiveBinaries(env) {
      async function include(fid, files) {
        for (var rel of Object.keys(files || {})) {
          if (!files[rel].remote_stream) continue;
          if (!files[rel].binary) throw new Error("缺少完整数据 " + rel);
          var data = await readBinaryRange(fid, rel);
          files[rel] = { base64: _u8ToBase64(new Uint8Array(data)) };
        }
      }
      await include(env.primary_figure_id, env.bundle_files);
      for (var id of Object.keys(env.project_crystals || {})) await include(id, env.project_crystals[id].bundle_files);
    }

    async function mountDirectoryHandle(dirHandle) {
      var handles = {}, writable = false;
      function commit() {
        _rootDirHandle = dirHandle;
        _figureHandles = handles;
        _canWrite = writable;
      }
      try {
        if (typeof dirHandle.queryPermission === "function") {
          var perm = await dirHandle.queryPermission({ mode: "readwrite" });
          writable = perm === "granted";
        }
      } catch (e) {}

      // Check whether user picked a single `.gloss/` directory or a project directory containing `*.gloss/`
      var hasRootAssetMap = false;
      var glossDirs = {};
      var workDirs = {};
      var viewDirs = {};
      var spaceDir = null;
      var projectIndexFile = null;

      for await (var entry of dirHandle.values()) {
        if (entry.kind === "file" && entry.name === "asset-map.json") {
          hasRootAssetMap = true;
        } else if (entry.kind === "file" && entry.name === ".gloss-project.json") {
          projectIndexFile = entry;
        } else if (entry.kind === "directory") {
          if (entry.name.endsWith(".gloss")) {
            glossDirs[entry.name.slice(0, -6)] = entry;
          } else if (entry.name.endsWith(".gloss.work")) {
            workDirs[entry.name.slice(0, -11)] = entry;
          } else if (entry.name.endsWith(".gloss.view")) {
            viewDirs[entry.name.slice(0, -11)] = entry;
          } else if (entry.name === ".gloss-space") {
            spaceDir = entry;
          }
        }
      }

      if (hasRootAssetMap) {
        // Single read-only `.gloss/` crystal selected directly -> disable in-place write (no sibling parent handle)
        writable = false;
        var singleFid = String(dirHandle.name || "local_crystal").replace(/\.gloss$/i, "");
        var singleEntry = await _readCrystalFromDirHandle(dirHandle, null, null, singleFid, handles);
        commit();
        if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.setBrowserFsHandle) {
          GlossDataAdapter.setBrowserFsHandle({ kind: "dir", readonly: true });
        }
        return {
          format: "gloss-living-crystal",
          share_mode: "archive",
          browser_fs: true,
          browser_fs_writable: false,
          primary_figure_id: singleFid,
          capture_id: singleEntry.capture_id,
          schema_version: singleEntry.schema_version,
          bundle_files: singleEntry.bundle_files,
          views: singleEntry.views,
          artifacts: singleEntry.artifacts,
          workspace: singleEntry.workspace,
          audit_summary: singleEntry.audit_summary,
          project_crystals: {},
        };
      }

      var figIds = Object.keys(glossDirs).sort();
      if (!figIds.length) {
        throw new Error("未在该文件夹中找到 .gloss 图表目录");
      }
      var entries = await Promise.all(figIds.map(function (fid) {
        return _readCrystalFromDirHandle(glossDirs[fid], workDirs[fid] || null, viewDirs[fid] || null, fid, handles);
      }));

      var primaryEntry = entries[0];
      var pcs = {};
      entries.forEach(function (ent) {
        if (ent.figure_id === primaryEntry.figure_id) {
          pcs[ent.figure_id] = { $ref_primary: true, figure_id: ent.figure_id, title: ent.title, engine: ent.engine, parent_capture_id: ent.parent_capture_id };
        } else {
          pcs[ent.figure_id] = ent;
        }
      });

      var projSlice = { trajectories: {}, lineage_edges: [], figures: [] };
      if (projectIndexFile) {
        try {
          var pf = await projectIndexFile.getFile();
          var idxDoc = JSON.parse(await pf.text());
          projSlice.lineage_edges = idxDoc.lineage_edges || [];
          projSlice.figures = idxDoc.figures || [];
        } catch (e) {}
      }

      var projArts = { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} };
      if (spaceDir) {
        var spRes = await _readWorkFromDir(spaceDir);
        projArts = spRes.artifacts;
      }

      commit();
      if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.setBrowserFsHandle) {
        GlossDataAdapter.setBrowserFsHandle({ kind: "dir", readonly: !_canWrite, rootName: dirHandle.name });
      }

      return {
        format: "gloss-living-crystal",
        share_mode: "archive",
        browser_fs: true,
        browser_fs_writable: _canWrite,
        active_project_id: dirHandle.name,
        primary_figure_id: primaryEntry.figure_id,
        capture_id: primaryEntry.capture_id,
        schema_version: primaryEntry.schema_version,
        bundle_files: primaryEntry.bundle_files,
        views: primaryEntry.views,
        artifacts: primaryEntry.artifacts,
        project_artifacts: projArts,
        workspace: primaryEntry.workspace,
        audit_summary: primaryEntry.audit_summary,
        project_slice: projSlice,
        project_crystals: pcs,
      };
    }

    async function openDirectoryPicker() {
      if (!isDirectoryPickerSupported()) {
        throw new Error("当前浏览器不支持 File System Access API，请使用「打开本地图表」或拖入目录 / .gloss.zip");
      }
      var dirHandle;
      try {
        dirHandle = await window.showDirectoryPicker({ mode: "readwrite" });
      } catch (e) {
        if (e && e.name === "AbortError") return null;
        dirHandle = await window.showDirectoryPicker({ mode: "read" });
      }
      return mountDirectoryHandle(dirHandle);
    }

    return {
      unmount: unmount,
      isDirectoryPickerSupported: isDirectoryPickerSupported,
      canWrite: canWrite,
      sha256Bytes: sha256Bytes,
      verifyManifestBytes: verifyManifestBytes,
      parseZipArchive: parseZipArchive,
      importZipFile: importZipFile,
      inlineArchiveBinaries: inlineArchiveBinaries,
      mountDirectoryHandle: mountDirectoryHandle,
      openDirectoryPicker: openDirectoryPicker,
      writeWorkJson: writeWorkJson,
      readBinaryRange: readBinaryRange,
    };
  })();
