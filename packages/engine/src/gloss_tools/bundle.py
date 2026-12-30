"""Read-only, zero-mutation loader for .gloss directories, archives, and .gloss.html living crystals."""

from __future__ import annotations

from array import array
import base64
import csv
from functools import cached_property
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import tarfile
from typing import Any
import zipfile
import zlib

from . import _core_bridge

CRYSTAL_SCRIPT_RE = re.compile(
    r'<script([^>]*)id=["\']gloss-crystal-payload["\']([^>]*)>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)

LAZY_CHUNK_SCRIPT_RE = re.compile(
    r'<script([^>]*type=["\']application/x-gloss-gzip["\'][^>]*)>(.*?)</script>',
    re.DOTALL | re.IGNORECASE,
)
ATTR_RE = re.compile(r'([a-zA-Z0-9_-]+)=["\']([^"\']*)["\']')

MICRO_ENTITY_ROLES = {
    "cell_barcode",
    "cell_id",
    "spatial_bin",
    "spot_id",
    "barcode",
    "bin_id",
    "polygon_id",
    "observation_id",
}
MICRO_CARDINALITY_THRESHOLD = 2500
MEMBER_COLUMN_RE = re.compile(
    r"(?:gene_?id|gene_ids|core_enrichment|genes|gene_list|members|member_ids|leading_edge|pathway_genes|items)",
    re.IGNORECASE,
)
LEGACY_MEMBER_SEPARATOR = re.compile(r"[/,;]+")


def write_sparse_feature_sidecar(
    bundle_dir: str | Path,
    matrix_id: str,
    genes: list[str],
    n_obs: int,
    csc_columns: dict[str, tuple[list[int], list[float]]],
    *,
    barcodes: list[str] | None = None,
) -> dict[str, Any]:
    """Write a zero-dependency zlib-per-column CSC sparse feature sidecar (`tables/sparse_<id>.{json,bin}`)."""
    bdir = Path(bundle_dir)
    tdir = bdir / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    bin_path = tdir / f"sparse_{matrix_id}.bin"
    meta_path = tdir / f"sparse_{matrix_id}.json"

    buf = bytearray()
    col_index: dict[str, list[int]] = {}
    ordered_genes = list(dict.fromkeys(str(g) for g in genes))
    for g in ordered_genes:
        idxs, vals = csc_columns.get(g, ([], []))
        nnz = min(len(idxs), len(vals))
        idx_arr = array("I", (int(x) for x in idxs[:nnz]))
        val_arr = array("f", (float(v) for v in vals[:nnz]))
        # Little-endian canonical payload: <uint32 nnz><uint32 idx...><float32 val...>
        raw_col = struct.pack("<I", nnz) + idx_arr.tobytes() + val_arr.tobytes()
        comp = zlib.compress(raw_col, level=6)
        off = len(buf)
        buf.extend(comp)
        col_index[g] = [off, len(comp), nnz]

    bin_path.write_bytes(bytes(buf))
    meta_doc: dict[str, Any] = {
        "format": "gloss-sparse-csc-v1",
        "matrix_id": matrix_id,
        "n_obs": int(n_obs),
        "n_genes": len(ordered_genes),
        "genes": ordered_genes,
        "col_index": col_index,
        "bin_path": f"tables/sparse_{matrix_id}.bin",
        "bin_bytes": len(buf),
    }
    if barcodes is not None:
        meta_doc["barcodes_count"] = len(barcodes)
    meta_path.write_text(json.dumps(meta_doc, separators=(",", ":")) + "\n", encoding="utf-8")
    return meta_doc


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
        self._lazy_gz_chunks: dict[str, str] = {}
        self._living_envelope: dict[str, Any] | None = None

        if self.path.is_dir():
            self._kind = "dir"
        elif self.path.suffix.lower() in (".html", ".htm"):
            self._kind = "html"
            html_text = self.path.read_text(encoding="utf-8")
            m = CRYSTAL_SCRIPT_RE.search(html_text)
            if not m:
                raise ValueError(f"HTML file does not contain a gloss-crystal-payload block: {self.path}")
            attrs = f"{m.group(1)} {m.group(2)}".lower()
            raw_body = m.group(3).strip()
            if "gzip" in attrs or (raw_body and not raw_body.startswith("{")):
                raw_json_bytes = gzip.decompress(base64.b64decode(raw_body))
                payload = json.loads(raw_json_bytes.decode("utf-8"))
            else:
                payload = json.loads(raw_body)
            self._living_envelope = payload
            primary_fig_id = str(payload.get("primary_figure_id") or "")
            bundle_files = payload.get("bundle_files") or {}
            for rel, entry in bundle_files.items():
                if isinstance(entry, dict) and entry.get("lazy_chunk"):
                    continue
                if isinstance(entry, dict) and "base64" in entry:
                    self._mem_files[rel] = base64.b64decode(entry["base64"])
                elif isinstance(entry, dict) and "text" in entry:
                    self._mem_files[rel] = str(entry["text"]).encode("utf-8")
                elif isinstance(entry, str):
                    self._mem_files[rel] = entry.encode("utf-8")
            # Register two-tier lazy gzip chunks for transparent on-demand reads
            for cm in LAZY_CHUNK_SCRIPT_RE.finditer(html_text):
                cattrs = dict(ATTR_RE.findall(cm.group(1)))
                c_fig = cattrs.get("data-crystal", "")
                c_rel = cattrs.get("data-file", "").lstrip("/")
                if c_rel and (not c_fig or not primary_fig_id or c_fig == primary_fig_id):
                    self._lazy_gz_chunks[c_rel] = cm.group(2).strip()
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
        self._col_cache: dict[tuple[str, str], list[str]] = {}
        self._table_cols_cache: dict[str, list[str]] = {}
        self._sparse_meta_cache: dict[str, dict[str, Any]] = {}
        self._sparse_vec_cache: dict[tuple[str, str], tuple[list[int], list[float]]] = {}
        self._polygon_cache: dict[str, dict[str, Any]] = {}
        self._point_row_cache: dict[str, dict[str, str]] = {}
        self._sequential_row_ids: dict[str, bool] = {}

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

    @property
    def is_derived_package(self) -> bool:
        env = self._living_envelope
        if not isinstance(env, dict):
            return False
        if env.get("derived_package") is True:
            return True
        return str(env.get("format") or "") in ("gloss-derived-review", "gloss-derived-public")

    @property
    def share_mode(self) -> str:
        env = self._living_envelope
        if isinstance(env, dict) and env.get("share_mode"):
            return str(env["share_mode"])
        if self.is_derived_package:
            fmt = str((env or {}).get("format") or "")
            return "public" if "public" in fmt else "review"
        return "archive"

    @property
    def derived_manifest(self) -> dict[str, Any] | None:
        env = self._living_envelope
        if isinstance(env, dict) and isinstance(env.get("derived_manifest"), dict):
            return env["derived_manifest"]
        return None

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
        return rel in self._mem_files or rel in self._lazy_gz_chunks

    def list_files(self) -> list[str]:
        if self._kind == "dir":
            out: list[str] = []
            for p in sorted(self.path.rglob("*")):
                if p.is_file():
                    out.append(p.relative_to(self.path).as_posix())
            return out
        return sorted(set(self._mem_files.keys()) | set(self._lazy_gz_chunks.keys()))

    def read_bytes(self, rel_path: str) -> bytes:
        rel = rel_path.lstrip("/")
        if self._kind == "dir":
            fp = self.path / rel
            if not fp.is_file():
                raise FileNotFoundError(f"Missing bundle file '{rel}' in {self.path}")
            return fp.read_bytes()
        if rel in self._mem_files:
            return self._mem_files[rel]
        if rel in self._lazy_gz_chunks:
            raw = gzip.decompress(base64.b64decode(self._lazy_gz_chunks[rel]))
            self._mem_files[rel] = raw
            return raw
        raise FileNotFoundError(f"Missing bundle file '{rel}' in {self.path}")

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
    def member_delimiters(self) -> dict[tuple[str, str], re.Pattern[str]]:
        """Resolve row-bound list columns without treating scalar IDs or prose as lists."""
        fields: dict[tuple[str, str], re.Pattern[str]] = {}
        for entity in self.asset_map.get("entities") or []:
            for binding in entity.get("bindings") or []:
                tid, col = binding.get("table_id"), binding.get("column")
                delim = binding.get("delimiter")
                if tid and col and binding.get("axis") != "col" and isinstance(delim, str) and delim:
                    fields[tid, col] = re.compile(re.escape(delim))
        raw = self.load_table("raw")
        if raw:
            for col in raw[0]:
                if ("raw", col) in fields or not MEMBER_COLUMN_RE.fullmatch(col):
                    continue
                if any(LEGACY_MEMBER_SEPARATOR.search(str(r.get(col) or "")) for r in raw[1]):
                    fields["raw", col] = LEGACY_MEMBER_SEPARATOR
        return fields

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

    def list_tables(self) -> list[str]:
        out: set[str] = set()
        for rel in self.list_files():
            if not rel.startswith("tables/"):
                continue
            name = rel[len("tables/") :]
            if "/" in name:
                continue
            if name.endswith(".csv.gz"):
                out.add(name[: -len(".csv.gz")])
            elif name.endswith(".csv"):
                out.add(name[: -len(".csv")])
            elif name.endswith(".parquet"):
                out.add(name[: -len(".parquet")])
        return sorted(out)

    def has_table(self, table_id: str) -> bool:
        return (
            self.exists(f"tables/{table_id}.csv")
            or self.exists(f"tables/{table_id}.csv.gz")
            or self.exists(f"tables/{table_id}.parquet")
        )

    def table_columns(self, table_id: str) -> list[str]:
        if table_id in self._table_cols_cache:
            return list(self._table_cols_cache[table_id])
        if table_id in self._table_cache:
            cols = self._table_cache[table_id][0]
            self._table_cols_cache[table_id] = cols
            return list(cols)
        # Check schema.json first for O(1) column names without touching 50k-row CSV
        sch = self.table_schemas.get(table_id)
        if sch and isinstance(sch.get("columns"), list):
            cols = [str(c.get("name")) for c in sch["columns"] if isinstance(c, dict) and c.get("name")]
            if cols:
                self._table_cols_cache[table_id] = cols
                return list(cols)
        csv_rel = f"tables/{table_id}.csv"
        cgz_rel = f"tables/{table_id}.csv.gz"
        pq_rel = f"tables/{table_id}.parquet"
        if self._kind == "dir" and (self.path / csv_rel).is_file():
            with (self.path / csv_rel).open("r", encoding="utf-8", newline="") as fh:
                hdr = next(csv.reader(fh), [])
            self._table_cols_cache[table_id] = hdr
            return list(hdr)
        if self.exists(csv_rel):
            first_nl = self.read_bytes(csv_rel).split(b"\n", 1)[0].decode("utf-8", errors="replace")
            hdr = next(csv.reader(io.StringIO(first_nl)), [])
            self._table_cols_cache[table_id] = hdr
            return list(hdr)
        if self.exists(cgz_rel):
            with gzip.GzipFile(fileobj=io.BytesIO(self.read_bytes(cgz_rel))) as gz:
                first_line = gz.readline().decode("utf-8", errors="replace")
            hdr = next(csv.reader(io.StringIO(first_line)), [])
            self._table_cols_cache[table_id] = hdr
            return list(hdr)
        if self.exists(pq_rel):
            try:
                import pyarrow.parquet as pq  # type: ignore[import-not-found]
                pf = pq.ParquetFile(io.BytesIO(self.read_bytes(pq_rel)))
                hdr = list(pf.schema_arrow.names)
                self._table_cols_cache[table_id] = hdr
                return list(hdr)
            except ImportError:
                pass
        return []

    def load_columns(
        self,
        table_id: str,
        columns: list[str] | None = None,
    ) -> dict[str, list[str]] | None:
        """Columnar lazy slice reader avoiding full-table `list[dict[str,str]]` inflation on 50k+ row tables."""
        all_cols = self.table_columns(table_id)
        if not all_cols and not self.has_table(table_id):
            return None
        wanted = [c for c in (columns or all_cols) if (not all_cols or c in all_cols)]
        if not wanted:
            return {}

        # Fast hit: every requested column already cached
        if all((table_id, c) in self._col_cache for c in wanted):
            return {c: self._col_cache[(table_id, c)] for c in wanted}

        # If full row-dict table is already loaded in memory, project directly
        if table_id in self._table_cache:
            _, rows = self._table_cache[table_id]
            for c in wanted:
                if (table_id, c) not in self._col_cache:
                    self._col_cache[(table_id, c)] = [r.get(c, "") for r in rows]
            return {c: self._col_cache[(table_id, c)] for c in wanted}

        missing = [c for c in wanted if (table_id, c) not in self._col_cache]
        pq_rel = f"tables/{table_id}.parquet"
        csv_rel = f"tables/{table_id}.csv"
        cgz_rel = f"tables/{table_id}.csv.gz"

        if self.exists(pq_rel):
            try:
                import pyarrow.parquet as pq  # type: ignore[import-not-found]
                tbl = pq.read_table(io.BytesIO(self.read_bytes(pq_rel)), columns=missing)
                pydict = tbl.to_pydict()
                for c in missing:
                    vals = pydict.get(c) or []
                    self._col_cache[(table_id, c)] = ["" if v is None else str(v) for v in vals]
                return {c: self._col_cache[(table_id, c)] for c in wanted}
            except ImportError as exc:
                raise RuntimeError(
                    f"Table '{table_id}' is stored as Parquet; install pyarrow (`pip install gloss-tools[parquet]`)."
                ) from exc

        def _stream_csv_cols(reader: Any) -> None:
            hdr = next(reader, None)
            if not hdr:
                return
            self._table_cols_cache[table_id] = list(hdr)
            col_pos = [(c, hdr.index(c)) for c in missing if c in hdr]
            if not col_pos:
                return
            buckets: dict[str, list[str]] = {c: [] for c, _ in col_pos}
            max_i = max(idx for _, idx in col_pos)
            for row in reader:
                rlen = len(row)
                if rlen > max_i:
                    for c, idx in col_pos:
                        buckets[c].append(row[idx])
                else:
                    for c, idx in col_pos:
                        buckets[c].append(row[idx] if idx < rlen else "")
            for c, arr in buckets.items():
                self._col_cache[(table_id, c)] = arr

        if self._kind == "dir" and (self.path / csv_rel).is_file():
            with (self.path / csv_rel).open("r", encoding="utf-8", newline="") as fh:
                _stream_csv_cols(csv.reader(fh))
        elif self.exists(csv_rel):
            _stream_csv_cols(csv.reader(io.StringIO(self.read_text(csv_rel))))
        elif self.exists(cgz_rel):
            text = gzip.decompress(self.read_bytes(cgz_rel)).decode("utf-8")
            _stream_csv_cols(csv.reader(io.StringIO(text)))
        else:
            return None

        return {c: self._col_cache.get((table_id, c), []) for c in wanted}

    def list_sparse_matrices(self) -> list[str]:
        out: list[str] = []
        for rel in self.list_files():
            if rel.startswith("tables/sparse_") and rel.endswith(".json"):
                mid = rel[len("tables/sparse_") : -len(".json")]
                if mid:
                    out.append(mid)
        return sorted(out)

    def _load_sparse_meta(self, matrix_id: str) -> dict[str, Any] | None:
        if matrix_id in self._sparse_meta_cache:
            return self._sparse_meta_cache[matrix_id]
        rel = f"tables/sparse_{matrix_id}.json"
        if not self.exists(rel):
            return None
        doc = self.read_json(rel)
        if isinstance(doc, dict):
            self._sparse_meta_cache[matrix_id] = doc
            return doc
        return None

    def sparse_genes(self, matrix_id: str) -> list[str]:
        meta = self._load_sparse_meta(matrix_id)
        return list((meta or {}).get("genes") or [])

    def load_sparse_feature_pairs(self, matrix_id: str, gene: str) -> tuple[list[int], list[float]] | None:
        """Read a single gene's sparse (row_indices, float_values) in O(nnz) using pure stdlib zlib+array."""
        key = (matrix_id, gene)
        if key in self._sparse_vec_cache:
            return self._sparse_vec_cache[key]
        meta = self._load_sparse_meta(matrix_id)
        if not meta:
            return None
        spec = (meta.get("col_index") or {}).get(gene)
        if not spec or len(spec) < 3:
            return None
        off, clen, _ = int(spec[0]), int(spec[1]), int(spec[2])
        bin_rel = str(meta.get("bin_path") or f"tables/sparse_{matrix_id}.bin")
        if self._kind == "dir" and (self.path / bin_rel).is_file():
            with (self.path / bin_rel).open("rb") as fh:
                fh.seek(off)
                comp = fh.read(clen)
        else:
            raw_all = self.read_bytes(bin_rel)
            comp = raw_all[off : off + clen]
        rs_csc = _core_bridge.decode_sparse_csc_column_fast(comp)
        if rs_csc is not None:
            self._sparse_vec_cache[key] = rs_csc
            return rs_csc
        raw_col = zlib.decompress(comp)
        nnz = struct.unpack("<I", raw_col[:4])[0]
        idx_end = 4 + 4 * nnz
        idx_arr = array("I")
        idx_arr.frombytes(raw_col[4:idx_end])
        val_arr = array("f")
        val_arr.frombytes(raw_col[idx_end : idx_end + 4 * nnz])
        res = (list(idx_arr), list(val_arr))
        self._sparse_vec_cache[key] = res
        return res

    def load_sparse_feature(self, matrix_id: str, gene: str) -> list[float] | None:
        meta = self._load_sparse_meta(matrix_id)
        if not meta:
            return None
        pairs = self.load_sparse_feature_pairs(matrix_id, gene)
        if pairs is None:
            return None
        n_obs = int(meta.get("n_obs") or 0)
        dense = [0.0] * n_obs
        for i, v in zip(*pairs):
            if 0 <= i < n_obs:
                dense[i] = float(v)
        return dense

    def list_polygon_files(self) -> list[str]:
        out: list[str] = []
        for rel in self.list_files():
            if rel.startswith("scene/polygons/") and rel.endswith(".json"):
                out.append(rel[len("scene/polygons/") : -len(".json")])
        return sorted(out)

    def load_polygons(self, leaf_id: str) -> dict[str, Any] | None:
        if leaf_id in self._polygon_cache:
            return self._polygon_cache[leaf_id]
        rel = f"scene/polygons/{leaf_id}.json"
        if not self.exists(rel):
            return None
        doc = self.read_json(rel)
        if isinstance(doc, dict):
            self._polygon_cache[leaf_id] = doc
            return doc
        return None

    def point_row_overrides(self, layer: dict[str, Any] | None) -> dict[str, str]:
        """Resolve contradictory subset ordinals without changing either table.

        Keys are built row IDs. An empty value suppresses a bad binding when
        the exact source coordinates are missing or ambiguous. Only consider
        unchanged numeric axes, never screen distances or movable text.
        """
        if not layer:
            return {}
        acc = layer.get("row_accounting") or {}
        raw, built = layer.get("raw_table"), layer.get("built_table")
        if (
            not raw or not built or raw == built
            or int(acc.get("n_filtered_subset") or 0) <= 0
            or layer.get("geom") not in ("GeomPoint", "NewGeomPoint")
            or layer.get("stat") not in ("StatIdentity", "NewStatIdentity")
            or layer.get("position") != "PositionIdentity"
        ):
            return {}
        if built in self._point_row_cache:
            return self._point_row_cache[built]
        panels = (self.asset_map.get("ir") or {}).get("panels") or []
        if any((p.get(k) or "identity") != "identity" for p in panels for k in ("x_trans", "y_trans")):
            return {}
        aes = layer.get("aes") or {}
        x, y = aes.get("x"), aes.get("y")
        cols = self.table_columns(raw)
        if x not in cols or y not in cols or not {"x", "y", "_raw_row_id"}.issubset(self.table_columns(built)):
            return {}
        src = self.load_columns(raw, ["_row_id", x, y])
        pts = self.load_columns(built, ["_row_id", "_raw_row_id", "x", "y"])
        if not src or not pts:
            return {}
        complete = not acc.get("n_raw") or len(src[x]) == int(acc["n_raw"])
        by_xy: dict[tuple[float, float], str] = {}
        by_id: dict[str, tuple[float, float] | None] = {}
        for i, (sx, sy) in enumerate(zip(src[x], src[y])):
            a, b = parse_float(sx), parse_float(sy)
            rid = src["_row_id"][i] if "_row_id" in src else str(i + 1)
            if a is None or b is None:
                by_id[rid] = None  # A discrete axis need not match its numeric scale.
                continue
            by_id[rid] = (a, b)
            if complete:
                by_xy[a, b] = "" if (a, b) in by_xy else rid
        overrides: dict[str, str] = {}
        for i, (px, py, claimed) in enumerate(zip(pts["x"], pts["y"], pts["_raw_row_id"])):
            a, b = parse_float(px), parse_float(py)
            if a is None or b is None or not claimed.isdigit():
                continue
            if claimed in by_id and by_id[claimed] in (None, (a, b)):
                continue
            brid = pts["_row_id"][i] if "_row_id" in pts else str(i + 1)
            overrides[brid] = by_xy.get((a, b), "")
        self._point_row_cache[built] = overrides
        return overrides

    def load_table(self, table_id: str) -> tuple[list[str], list[dict[str, str]]] | None:
        if table_id in self._table_cache:
            return self._table_cache[table_id]

        csv_rel = f"tables/{table_id}.csv"
        cgz_rel = f"tables/{table_id}.csv.gz"
        pq_rel = f"tables/{table_id}.parquet"

        if self.exists(csv_rel):
            text = self.read_text(csv_rel)
            reader = csv.DictReader(io.StringIO(text))
            cols = list(reader.fieldnames or [])
            rows = list(reader)
            self._table_cache[table_id] = (cols, rows)
            return cols, rows

        if self.exists(cgz_rel):
            text = gzip.decompress(self.read_bytes(cgz_rel)).decode("utf-8")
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
        positions: dict[tuple[str, int], list[int]] = {}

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
                    cols_avail = self.table_columns(tid)
                    req = [c for c in ("_row_id", col) if c in cols_avail]
                    cdata = self.load_columns(tid, req) if req else None
                    if not cdata or col not in cdata:
                        continue
                    id_arr = cdata.get("_row_id")
                    val_arr = cdata[col]
                    # Validate the immutable ID column once. An ordinal lookup is safe only
                    # for a proven 1..N sequence (or a table without an ID column).
                    key = (tid, len(val_arr))
                    if key not in positions:
                        if tid not in self._sequential_row_ids:
                            self._sequential_row_ids[tid] = not id_arr or all(
                                item == str(i) for i, item in enumerate(id_arr, start=1)
                            )
                        if self._sequential_row_ids[tid]:
                            positions[key] = [rid - 1 for rid in rset if 1 <= rid <= len(val_arr)]
                        else:
                            # Keep every occurrence, including out-of-order IDs and the
                            # legacy ordinal fallback for missing or nonnumeric cells.
                            positions[key] = []
                            for idx in range(len(val_arr)):
                                item = id_arr[idx] if id_arr and idx < len(id_arr) else ""
                                rid = int(item) if str(item).isdigit() else idx + 1
                                if rid in rset:
                                    positions[key].append(idx)
                    for idx in positions[key]:
                        v = str(val_arr[idx] or "").strip()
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
