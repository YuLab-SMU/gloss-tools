"""Freeze regenerated showcase inputs for offline tests. Run only on clean demo workspaces."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "packages" / "testdata"
PROJECTS = {"coffee": "output", "graph": "output_cellgemma_live"}
LEDGERS = {"workspace.json", "hypotheses.json", "evidence.json", "decisions.json", "claims.json"}


def pack(name: str, source: Path) -> None:
    files = [p for p in source.glob("*.gloss/**/*") if p.is_file()]
    if not files:
        raise FileNotFoundError(source)
    if name == "coffee":
        files.extend(p for p in source.glob("*.gloss.work/*.json") if p.name in LEDGERS)
        files.append(source / "context/ops_weekly_memo.md")
    entries = []
    for path in sorted(files):
        rel = path.relative_to(source)
        data = path.read_bytes()
        if rel.parts[0].endswith(".work"):
            data = data.replace(source.as_uri().encode(), b"fixture://coffee")
            data = data.replace(str(source).encode() + b"/", b"")
        if any(s in data for s in (b"/Users/", b"/tmp/", b"/home/", b"/private/", b"/var/folders/")):
            raise ValueError(f"Local paths in {rel}. Regenerate the demos with / as working directory.")
        entries.append((rel.as_posix(), data))
    with ZipFile(TARGET / f"{name}.zip", "w") as archive:
        for rel, data in entries:
            archive.writestr(ZipInfo(rel), data, compress_type=ZIP_DEFLATED, compresslevel=9)


if __name__ == "__main__":
    for name, directory in PROJECTS.items():
        pack(name, ROOT / "showcase" / directory)
