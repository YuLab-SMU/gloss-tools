"""Read-only, zero-mutation loader for .gloss directories, archives, and .gloss.html living crystals."""

from __future__ import annotations

import base64
import csv
from functools import cached_property
import hashlib
import io
import json
import math
from pathlib import Path
import re
import tarfile
from typing import Any
import zipfile

CRYSTAL_SCRIPT_RE = re.compile(
    r'<script[^>]*id=["\']gloss-crystal-payload["\'][^>]*>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if math.isfinite(f) else None
    s = str(val).strip()
    if s in ("", "NA", "NaN", "null", "None"):
        return None
    if s in ("Inf", "+Inf", "-Inf"):
        return None
    try:
        f = float(s)
        return f if math.isfinite(f) else None
    except ValueError:
        return None


def quantile_r7(sorted_vals: list[float], p: float) -> float:
    """R default quantile(type = 7) linear interpolation."""
    n = len(sorted_vals)
    if n == 0:
        return float("nan")
    if n == 1:
        return sorted_vals[0]
    h = (n - 1) * p
    lo = int(math.floor(h))
    hi = min(n - 1, lo + 1)
    return sorted_vals[lo] + (h - lo) * (sorted_vals[hi] - sorted_vals[lo])


class GlossBundle:
    """Immutable read-only handle over a `.gloss` directory, `.zip`, `.tar.gz`, or `.gloss.html` crystal."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).resolve()
        if not self.path.exists():
            raise FileNotFoundError(f".gloss bundle not found: {self.path}")

        self._kind: str
        self._mem_files: dict[str, bytes] = {}
        self._living_envelope: dict[str, Any] | None = None

        if self.path.is_dir():
            self._kind = "dir"
        elif self.path.suffix.lower() in (".html", ".htm"):
            self._kind = "html"
            html_text = self.path.read_text(encoding="utf-8")
            m = CRYSTAL_SCRIPT_RE.search(html_text)
            if not m:
                raise ValueError(f"HTML file does not contain a gloss-crystal-payload block: {self.path}")
            payload = json.loads(m.group(1).strip())
            self._living_envelope = payload
            bundle_files = payload.get("bundle_files") or {}
            for rel, entry in bundle_files.items():
                if isinstance(entry, dict) and "base64" in entry:
                    self._mem_files[rel] = base64.b64decode(entry["base64"])
                elif isinstance(entry, dict) and "text" in entry:
                    self._mem_files[rel] = str(entry["text"]).encode("utf-8")
                elif isinstance(entry, str):
                    self._mem_files[rel] = entry.encode("utf-8")
        elif zipfile.is_zipfile(self.path):
            self._kind = "zip"
            with zipfile.ZipFile(self.path, "r") as zf:
                names = [n for n in zf.namelist() if not n.endswith("/")]
                prefix = self._detect_archive_prefix(names)
                for n in names:
                    rel = n[len(prefix) :] if prefix and n.startswith(prefix) else n
                    if rel:
                        self._mem_files[rel] = zf.read(n)
        elif tarfile.is_tarfile(self.path):
            self._kind = "tar"
            with tarfile.open(self.path, "r:*") as tf:
                members = [m for m in tf.getmembers() if m.isfile()]
                names = [m.name for m in members]
                prefix = self._detect_archive_prefix(names)
                for m in members:
                    rel = m.name[len(prefix) :] if prefix and m.name.startswith(prefix) else m.name
                    rel = rel.lstrip("./")
                    fobj = tf.extractfile(m)
                    if rel and fobj is not None:
                        self._mem_files[rel] = fobj.read()
        else:
            raise ValueError(f"Unsupported .gloss bundle container format: {self.path}")

        if not self.exists("asset-map.json"):
            raise ValueError(f"Invalid .gloss bundle (missing asset-map.json): {self.path}")

        self._table_cache: dict[str, tuple[list[str], list[dict[str, str]]]] = {}

    @staticmethod
    def _detect_archive_prefix(names: list[str]) -> str:
        for n in names:
            if n.endswith("manifest.json") and n != "manifest.json":
                idx = n.rfind("manifest.json")
                return n[:idx]
            if n.endswith("asset-map.json") and n != "asset-map.json":
                idx = n.rfind("asset-map.json")
                return n[:idx]
        return ""

    @property
    def container_kind(self) -> str:
        return self._kind

    @property
    def living_envelope(self) -> dict[str, Any] | None:
        return self._living_envelope

    def stem_path(self) -> Path:
        """Base `<dir>/<fig>.gloss` path used to locate sibling `.gloss.view` and `.gloss.work` sidecars."""
        name = self.path.name
        for suf in (".gloss.zip", ".gloss.tar.gz", ".gloss.tgz", ".gloss.html"):
            if name.lower().endswith(suf):
                base = name[: -len(suf)] + ".gloss"
                return self.path.parent / base
        if name.endswith(".zip") or name.endswith(".html"):
            return self.path.with_suffix("")
        return self.path

    def default_view_dir(self) -> Path:
        return Path(f"{self.stem_path()}.view")

    def default_work_dir(self) -> Path:
        return Path(f"{self.stem_path()}.work")

    def exists(self, rel_path: str) -> bool:
        rel = rel_path.lstrip("/")
        if self._kind == "dir":
            return (self.path / rel).is_file()
        return rel in self._mem_files

    def list_files(self) -> list[str]:
        if self._kind == "dir":
            out: list[str] = []
            for p in sorted(self.path.rglob("*")):
                if p.is_file():
                    out.append(p.relative_to(self.path).as_posix())
            return out
        return sorted(self._mem_files.keys())

    def read_bytes(self, rel_path: str) -> bytes:
        rel = rel_path.lstrip("/")
        if self._kind == "dir":
            fp = self.path / rel
            if not fp.is_file():
                raise FileNotFoundError(f"Missing bundle file '{rel}' in {self.path}")
            return fp.read_bytes()
        if rel not in self._mem_files:
            raise FileNotFoundError(f"Missing bundle file '{rel}' in {self.path}")
        return self._mem_files[rel]

    def read_text(self, rel_path: str) -> str:
        return self.read_bytes(rel_path).decode("utf-8")

    def read_json(self, rel_path: str) -> Any:
        return json.loads(self.read_text(rel_path))

    @cached_property
    def manifest(self) -> dict[str, Any]:
        if self.exists("manifest.json"):
            return self.read_json("manifest.json")
        return {}

    def manifest_sha256(self) -> str | None:
        if not self.exists("manifest.json"):
            return None
        return sha256_bytes(self.read_bytes("manifest.json"))

    @cached_property
    def asset_map(self) -> dict[str, Any]:
        return self.read_json("asset-map.json")

    @cached_property
    def omitted(self) -> list[dict[str, Any]]:
        if self.exists("omitted.json"):
            doc = self.read_json("omitted.json")
            return list(doc.get("omitted") or [])
        return []

    @cached_property
    def table_schemas(self) -> dict[str, dict[str, Any]]:
        if self.exists("tables/schema.json"):
            doc = self.read_json("tables/schema.json")
            return dict(doc.get("tables") or {})
        return {}

    @cached_property
    def session(self) -> dict[str, Any]:
        if self.exists("sources/session.json"):
            return self.read_json("sources/session.json")
        return {}

    @property
    def capture_id(self) -> str:
        return str(self.asset_map.get("capture_id") or self.manifest.get("capture_id") or "")

    @property
    def schema_version(self) -> str:
        return str(self.asset_map.get("schema_version") or self.manifest.get("schema_version") or "1.0.0")

    @property
    def parent_capture_id(self) -> str | None:
        val = self.asset_map.get("parent_capture_id") or self.manifest.get("parent_capture_id")
        return str(val) if val else None

    @cached_property
    def leaves(self) -> list[dict[str, Any]]:
        return list(self.read_json("scene/leaves.json")) if self.exists("scene/leaves.json") else []

    @cached_property
    def texts(self) -> list[dict[str, Any]]:
        return list(self.read_json("scene/texts.json")) if self.exists("scene/texts.json") else []

    @cached_property
    def elements(self) -> list[dict[str, Any]]:
        return list(self.read_json("scene/elements.json")) if self.exists("scene/elements.json") else []

    def load_table(self, table_id: str) -> tuple[list[str], list[dict[str, str]]] | None:
        if table_id in self._table_cache:
            return self._table_cache[table_id]

        csv_rel = f"tables/{table_id}.csv"
        pq_rel = f"tables/{table_id}.parquet"

        if self.exists(csv_rel):
            text = self.read_text(csv_rel)
            reader = csv.DictReader(io.StringIO(text))
            cols = list(reader.fieldnames or [])
            rows = list(reader)
            self._table_cache[table_id] = (cols, rows)
            return cols, rows

        if self.exists(pq_rel):
            try:
                import pyarrow.parquet as pq  # type: ignore[import-not-found]
            except ImportError as exc:
                raise RuntimeError(
                    f"Table '{table_id}' is stored as Parquet; install pyarrow (`pip install gloss-tools[parquet]`)."
                ) from exc
            tbl = pq.read_table(io.BytesIO(self.read_bytes(pq_rel)))
            cols = list(tbl.column_names)
            pydict = tbl.to_pydict()
            n = tbl.num_rows
            rows = [
                {c: ("" if pydict[c][i] is None else str(pydict[c][i])) for c in cols}
                for i in range(n)
            ]
            self._table_cache[table_id] = (cols, rows)
            return cols, rows

        return None

    def load_group_index(self, built_table_id: str) -> dict[str, list[int]]:
        rel = f"tables/groups_{built_table_id}.json"
        if not self.exists(rel):
            return {}
        raw = self.read_json(rel)
        out: dict[str, list[int]] = {}
        for k, vals in (raw or {}).items():
            if isinstance(vals, list):
                out[str(k)] = [int(v) for v in vals]
            elif isinstance(vals, int):
                out[str(k)] = [vals]
        return out

    def matrix_colnames(self, table_id: str) -> list[str]:
        loaded = self.load_table(table_id)
        if not loaded:
            return []
        cols, _ = loaded
        return [c for c in cols if c not in ("_row_id", "row_label")]

    def resolve_entities_for_rows(
        self,
        raw_rows_by_table: dict[str, set[int]],
        col_indices_by_table: dict[str, set[int]] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Map matched 1-based row IDs (and optional 1-based matrix column indices) to declared entities."""
        col_map = col_indices_by_table or {}
        hit: dict[str, dict[str, Any]] = {}

        for ent in self.asset_map.get("entities") or []:
            vals: set[str] = set()
            for b in ent.get("bindings") or []:
                tid = b.get("table_id")
                axis = b.get("axis", "row")
                col = b.get("column")
                if not tid:
                    continue
                if axis == "row" and col and tid in raw_rows_by_table:
                    rset = raw_rows_by_table[tid]
                    loaded = self.load_table(tid)
                    if not loaded:
                        continue
                    _, rows = loaded
                    for r in rows:
                        rid_s = r.get("_row_id", "")
                        if rid_s.isdigit() and int(rid_s) in rset:
                            v = (r.get(col) or "").strip()
                            if v and v != "NA":
                                vals.add(v)
                elif axis == "col" and tid in col_map:
                    cset = col_map[tid]
                    mcols = self.matrix_colnames(tid)
                    for ci in cset:
                        if 1 <= ci <= len(mcols):
                            vals.add(mcols[ci - 1])
            if vals:
                svals = sorted(vals)
                ek = str(ent.get("name") or ent.get("entity_role") or "entity")
                if ek in hit:
                    ek = f"{ent.get('entity_role', 'entity')}:{ek}"
                hit[ek] = {
                    "entity_role": ent.get("entity_role"),
                    "name": ent.get("name"),
                    "n": len(svals),
                    "values": svals,
                }
        return hit


def load_bundle(path: str | Path) -> GlossBundle:
    return GlossBundle(path)
