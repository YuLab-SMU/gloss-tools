# Offline integration inputs

Each test extracts its own copy into pytest's temporary directory. The archives contain the original manifest-locked files. The coffee example also includes synthetic investigation records, with machine paths replaced only in the adjacent work ledgers. Graph tests use the four compiled figures from the repository's recorded CellGemma example. No model calls or R runtime are needed to read either archive.

To refresh, use a **new checkout** with the R compiler and showcase dependencies installed. The two showcase generators replace their own output directories. Run from the filesystem root so the capture session does not record your home directory.

```sh
repo="$PWD"
(cd / && python3 "$repo/showcase/run_showcase.py" && python3 "$repo/showcase/run_live_colab_cellgemma.py")
python3 scripts/pack_test_projects.py
python3 -m pytest
```

Review the regenerated archive contents before committing. The initial snapshots were built with gloss 0.2.0 and R 4.5.2. Published snapshots are test inputs, not a new analysis.
