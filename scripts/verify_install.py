"""Verify a non-editable workspace install from outside the checkout (python -I)."""
from hashlib import sha256
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import subprocess
import sysconfig
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import gloss_tools
from gloss_tools.ecosystem import find_skills_dir
from gloss_tools.living_unit import load_canvas_template


ROOT = Path(__file__).resolve().parents[1]


def main():
    package = distribution("gloss-tools-workspace")
    version = package.version
    base = Path(gloss_tools.__file__).resolve().parent
    assert base == package.locate_file("gloss_tools").resolve()
    assert version == gloss_tools.__version__
    assert not any("_native/" in str(p) for p in package.files)
    for profile in ("full", "multi", "lite", "lite-accel"):
        assert load_canvas_template(profile) == (base / "_assets/templates" / f"canvas-{profile}.html").read_text()
    web = base / "_webapp"
    files = json.loads((web / "manifest.json").read_text())["files"]
    for name, meta in files.items():
        raw = (web / name).read_bytes()
        assert len(raw) == meta["bytes"] and sha256(raw).hexdigest()[:10] == meta["sha8"], name
    skills = find_skills_dir()
    assert skills == base / "_assets/skills"
    expected = {file.relative_to(ROOT / "packages/skills") for file in (ROOT / "packages/skills").glob("*/SKILL.md")}
    assert expected and {file.relative_to(skills) for file in skills.glob("*/SKILL.md")} == expected
    for file in (ROOT / "packages/skills").glob("*/references/*.md"):
        assert (skills / file.relative_to(ROOT / "packages/skills")).read_bytes() == file.read_bytes()

    with TemporaryDirectory() as folder:
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env.update(HOME=folder, USERPROFILE=folder)
        scripts = Path(sysconfig.get_path("scripts"))

        def run(command, *args, stdin=""):
            program = scripts / (command + (".exe" if os.name == "nt" else ""))
            return subprocess.check_output([program, *args], input=stdin, text=True, cwd=folder, env=env, timeout=30)

        for cli in ("glt", "gloss-tools"):
            assert run(cli, "--version").strip() == f"gloss-tools {version}"
        requests = [
            ("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                            "clientInfo": {"name": "install-test", "version": version}}),
            ("notifications/initialized", {}), ("tools/list", {}), ("resources/list", {}),
            ("resources/read", {"uri": "ui://gloss/research-unit"}), ("prompts/list", {}),
        ]
        data = "".join(json.dumps({"jsonrpc": "2.0", "method": method, "params": params,
                                   **({} if method.startswith("notifications/") else {"id": i})}) + "\n"
                       for i, (method, params) in enumerate(requests))
        results = {response["id"]: response["result"] for response in map(json.loads, run("gloss-mcp", stdin=data).splitlines())}
        assert results[0]["serverInfo"]["version"] == version
        tools = {item["name"] for item in results[2]["tools"]}
        assert len(tools) == 21 and "gloss_research_unit" in tools
        assert len(results[3]["resources"]) == len(expected) + 2
        assert 'data-transport="app"' in results[4]["contents"][0]["text"]
        assert len(results[5]["prompts"]) == 5

        project = Path(folder) / "example"
        with ZipFile(ROOT / "packages/testdata/coffee.zip") as archive:
            archive.extractall(project)
        focus = {"figure": "fig2_store_promo", "entities": ["S48"], "table": "raw"}
        answer = gloss_tools.answer_context(project, "S48", focus)
        assert answer["ok"] and len(answer["rows"]) == 1
        plan = dict(answer["plan"], blocks=[{"type": "rows", "refs": list(answer["rows"])}])
        saved = gloss_tools.save_unit(project, "check", plan=plan)
        assert saved["ok"], saved
        preview = json.loads(run("glt", "artifact", "unit", project, "--id", "check", "--share-mode", "review"))
        receipt = json.loads(run("glt", "artifact", "export-unit", project, "--id", "check",
                                 "--out", "review.html", "--expect-digest", preview["digest"]))
        assert receipt["verified"] and (Path(folder) / "review.html").is_file()
    print(f"Installed v{version}: CLI, MCP ({len(tools)} tools), {len(expected)} skills, Canvas and verified export passed.")


if __name__ == "__main__":
    main()
