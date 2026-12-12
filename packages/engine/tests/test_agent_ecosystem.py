"""End-to-end tests for Gloss Object Space artifacts, progressive query, and Agent ecosystem CLI carriers."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from gloss_tools import (
    GlossBundle,
    delete_artifact,
    export_living_unit,
    generate_hook_config,
    generate_mcp_config,
    get_artifact,
    inspect_space,
    install_skills,
    list_artifacts,
    list_skills,
    mount_ai_ui,
    put_artifact,
    query_bundle,
    read_skill,
    run_doctor,
    run_session_start_hook,
)
from gloss_tools.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def showcase_space(tmp_path_factory: pytest.TempPathFactory) -> Path:
    prebaked = REPO_ROOT / "showcase" / "output"
    out = tmp_path_factory.mktemp("gloss_agent_eco_fixture")
    if (prebaked / "fig2_store_promo.gloss" / "asset-map.json").is_file():
        for child in prebaked.iterdir():
            dst = out / child.name
            if child.is_dir():
                shutil.copytree(child, dst)
            else:
                shutil.copy2(child, dst)
        return out

    import sys

    sys.path.insert(0, str(REPO_ROOT / "showcase"))
    from run_showcase import run_showcase

    run_showcase(out)
    return out


def test_artifact_store_figure_project_guard_and_living_roundtrip(showcase_space: Path, tmp_path: Path) -> None:
    fig2 = showcase_space / "fig2_store_promo.gloss"
    wdir = tmp_path / "fig2.work"

    # Guardrail: refuse writing inside immutable .gloss directory
    blocked = put_artifact(fig2, "illegal", "hi", work_dir=fig2 / "bad_artifacts")
    assert blocked["ok"] is False
    assert blocked["error_code"] == "ERR_MUTATE_READONLY_CRYSTAL"

    # Put + update revision + read + list
    r1 = put_artifact(
        fig2,
        "custom-lens",
        "<div>v1 lens</div>",
        kind="widget",
        slot="dock",
        title="Custom Lens",
        summary="First revision",
        anchors={"entity_ids": ["S47"]},
        tags=["outlier", "interactive"],
        work_dir=wdir,
    )
    assert r1["ok"] is True
    assert r1["artifact"]["revision"] == 1
    assert Path(r1["file_path"]).is_file()

    r2 = put_artifact(
        fig2,
        "custom-lens",
        "<div>v2 lens refined</div>",
        kind="widget",
        summary="Refined revision",
        work_dir=wdir,
    )
    assert r2["ok"] is True
    assert r2["artifact"]["revision"] == 2
    assert r2["artifact"]["tags"] == ["interactive", "outlier"]

    got = get_artifact(fig2, "custom-lens", work_dir=wdir)
    assert got["ok"] is True
    assert got["artifact"]["stale"] is False
    assert "v2 lens refined" in got["content"]

    listed = list_artifacts(fig2, tag="outlier", work_dir=wdir)
    assert listed["count"] == 1

    # Living Research Unit (.gloss.html) embeds persisted artifacts and supports offline reading
    living_html = tmp_path / "fig2_with_artifacts.gloss.html"
    exp = export_living_unit(fig2, out_html_path=living_html, work_dir=wdir, project_dir=showcase_space)
    assert exp["ok"] is True
    assert "custom-lens" in exp["embedded_artifacts"]

    b_offline = GlossBundle(living_html)
    offline_got = get_artifact(b_offline, "custom-lens", work_dir=tmp_path / "nonexistent_offline_work")
    assert offline_got["ok"] is True
    assert "v2 lens refined" in offline_got["content"]

    # Project-level object space artifact (.gloss-space/artifacts)
    p_put = put_artifact(
        showcase_space,
        "narrative-board",
        {"panels": ["fig1_delivery_qc", "fig2_store_promo"], "order": "causal"},
        kind="layout",
        slot="stage",
        title="Project Narrative Layout",
        work_dir=tmp_path / "proj_space",
    )
    assert p_put["ok"] is True
    assert p_put["scope"] == "project"
    assert p_put["artifact"]["mime_type"] == "application/json"

    # Delete cleanly
    deleted = delete_artifact(fig2, "custom-lens", work_dir=wdir)
    assert deleted["ok"] is True
    assert deleted["remaining_count"] == 0

    # mount_ai_ui proxies directly into artifacts/ without creating ai_ui.json (zero dual-write)
    wdir_proxy = tmp_path / "proxy_only.work"
    mres = mount_ai_ui(
        fig2,
        views=[{"view_id": "bespoke-survival", "type": "survival_comparator", "slot": "bottom", "title": "Survival Lens", "html": "<p>km</p>", "js": "window.gloss.onUpdate(()=>{});"}],
        controls=[{"control_id": "ctrl-grp", "type": "custom_chips", "label": "Groups", "column": "campaign"}],
        work_dir=wdir_proxy,
    )
    assert mres["ok"] is True
    assert mres["proxied_to"] == "artifacts"
    assert not (wdir_proxy / "ai_ui.json").exists()
    art_got = get_artifact(fig2, "bespoke-survival", work_dir=wdir_proxy)
    assert art_got["ok"] is True
    assert art_got["artifact"]["slot"] == "drawer"
    assert "window.gloss.onUpdate" in art_got["content"]

    # Read-only legacy lift: untouched pre-vNext ai_ui.json is surfaced via list_artifacts without mutating disk
    wdir_legacy = tmp_path / "legacy_only.work"
    wdir_legacy.mkdir(parents=True, exist_ok=True)
    (wdir_legacy / "ai_ui.json").write_text(
        json.dumps({"views": [{"view_id": "OLD-V1", "type": "reactive_html", "title": "Legacy View", "html": "<b>old</b>"}]}),
        encoding="utf-8",
    )
    lifted = list_artifacts(fig2, include_content=True, work_dir=wdir_legacy)
    assert lifted["count"] == 1
    assert lifted["artifacts"][0]["artifact_id"] == "OLD-V1"
    assert "<b>old</b>" in lifted["artifacts"][0]["content"]
    assert not (wdir_legacy / "artifacts").exists()

    # Lean Main Container HTML check (5 primitives + window.gloss SDK + Spatial Comments embedded cleanly)
    html_text = living_html.read_text(encoding="utf-8")
    assert "window.gloss=api" in html_text
    assert "window.glossContainer" in html_text
    assert "comment-popover" in html_text
    assert "向 Agent 派发视觉意图" not in html_text


def test_progressive_query_across_dir_and_living_html(showcase_space: Path, tmp_path: Path) -> None:
    fig2 = showcase_space / "fig2_store_promo.gloss"
    living_html = tmp_path / "fig2_q.gloss.html"
    exp_q = export_living_unit(fig2, out_html_path=living_html, project_dir=showcase_space, claims=[])
    assert exp_q["ok"] is True and exp_q["written"] is True

    for target in (fig2, living_html):
        q_tables = query_bundle(target, kind="table")
        assert q_tables["ok"] is True
        assert any(t["table_id"] == "raw" for t in q_tables["tables"])

        q_rows = query_bundle(
            target,
            kind="table",
            table_id="raw",
            columns=["store_id", "promo_budget_k", "roi"],
            where={"promo_budget_k": {"gte": 10}},
            sort_by="promo_budget_k",
            descending=True,
            limit=5,
        )
        assert q_rows["ok"] is True
        assert q_rows["matched_rows"] >= 1
        assert len(q_rows["rows"]) <= 5
        assert "promo_budget_k" in q_rows["numeric_summary"]

        q_scene = query_bundle(target, kind="scene", section="scales")
        assert q_scene["ok"] is True
        assert q_scene["total"] >= 1

        q_src = query_bundle(target, kind="source")
        assert q_src["ok"] is True
        if q_src["files"]:
            first_src = q_src["files"][0]["path"]
            q_slice = query_bundle(target, kind="source", path=first_src, start_line=1, limit=20)
            assert q_slice["ok"] is True
            assert "1:" in q_slice["content"]


def test_ecosystem_skills_mcp_config_hooks_doctor_and_cli(showcase_space: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # 1. Skills list, read, install (copy + symlink + skip + force)
    sk = list_skills()
    assert sk["ok"] is True
    assert sk["count"] >= 6
    assert "gloss" in {s["name"] for s in sk["skills"]}
    assert read_skill("gloss-workbench-copilot")["ok"] is True

    dest_proj = tmp_path / "demo_project"
    dest_proj.mkdir()
    inst = install_skills(target="claude-code", scope="project", project_dir=dest_proj, mode="copy")
    assert inst["ok"] is True
    assert len(inst["installed"]) == sk["count"]
    assert (dest_proj / ".claude" / "skills" / "gloss" / "SKILL.md").is_file()

    # Re-install without --force skips cleanly
    inst2 = install_skills(target="claude-code", scope="project", project_dir=dest_proj, mode="copy", force=False)
    assert len(inst2["skipped"]) == sk["count"]

    # Install subset via symlink to custom dest
    custom_dest = tmp_path / "custom_skills"
    inst3 = install_skills(dest_dir=custom_dest, mode="symlink", skill_names=["gloss"])
    assert inst3["ok"] is True
    assert (custom_dest / "gloss").is_symlink()

    # 2. MCP config generation & safe JSON merge
    mcp_file = tmp_path / ".mcp.json"
    mcp_file.write_text(json.dumps({"mcpServers": {"other-server": {"command": "echo"}}}), encoding="utf-8")
    cfg_res = generate_mcp_config(client="claude-code", write_path=mcp_file)
    assert cfg_res["ok"] is True
    merged = json.loads(mcp_file.read_text(encoding="utf-8"))
    assert "other-server" in merged["mcpServers"]
    assert "gloss-mcp" in merged["mcpServers"]

    codex_cfg = generate_mcp_config(client="codex")
    assert codex_cfg["ok"] is True
    assert "[mcp_servers.gloss-mcp]" in codex_cfg["rendered"]

    http_cfg = generate_mcp_config(client="antigravity", transport="http", port=8799)
    assert http_cfg["config"]["mcpServers"]["gloss-mcp"]["serverUrl"] == "http://127.0.0.1:8799/mcp"

    # 3. SessionStart hook: silent on empty dir, rich XML digest on gloss space
    empty_dir = tmp_path / "empty_repo"
    empty_dir.mkdir()
    hk_empty = run_session_start_hook(empty_dir)
    assert hk_empty["found"] is False
    assert hk_empty["digest"] == ""

    hk_gloss = run_session_start_hook(showcase_space)
    assert hk_gloss["found"] is True
    assert "<gloss_space_context" in hk_gloss["digest"]
    assert "fig2_store_promo" in hk_gloss["digest"]

    hk_cfg = generate_hook_config(client="claude-code")
    assert hk_cfg["ok"] is True
    assert "SessionStart" in hk_cfg["config"]["hooks"]

    # 4. Doctor
    doc = run_doctor(showcase_space)
    assert doc["ok"] is True
    assert doc["checks"]["skills"]["count"] >= 6
    assert doc["checks"]["workspace"]["count"] >= 1

    # 5. CLI end-to-end smoke (compact format, space, query, artifact put/get --raw/rm, hook --raw, skills, doctor)
    fig2 = showcase_space / "fig2_store_promo.gloss"
    wdir = tmp_path / "cli_art_work"
    assert cli_main(["--format", "compact", "space", str(fig2)]) == 0
    out_space = capsys.readouterr().out.strip()
    assert "\n" not in out_space
    assert json.loads(out_space)["scope"] == "figure"

    assert cli_main(["query", str(fig2), "--kind", "table", "--table", "raw", "--limit", "3"]) == 0
    capsys.readouterr()

    assert cli_main(
        [
            "artifact",
            "put",
            str(fig2),
            "--id",
            "cli-note",
            "--kind",
            "note",
            "--content",
            "# Finding\nS47 peak queue",
            "--work-dir",
            str(wdir),
        ]
    ) == 0
    capsys.readouterr()

    assert cli_main(["artifact", "get", str(fig2), "--id", "cli-note", "--raw", "--work-dir", str(wdir)]) == 0
    raw_txt = capsys.readouterr().out
    assert "S47 peak queue" in raw_txt

    assert cli_main(["artifact", "rm", str(fig2), "--id", "cli-note", "--work-dir", str(wdir)]) == 0
    capsys.readouterr()

    assert cli_main(["hook", "session-start", str(empty_dir), "--raw"]) == 0
    assert capsys.readouterr().out == ""

    assert cli_main(["hook", "session-start", str(showcase_space), "--raw"]) == 0
    assert "<gloss_space_context" in capsys.readouterr().out

    assert cli_main(["skills", "list"]) == 0
    capsys.readouterr()

    assert cli_main(["doctor", str(showcase_space)]) == 0
    capsys.readouterr()


def test_spatial_comments_lifecycle_cli_hook_and_living_html(
    showcase_space: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from gloss_tools import (
        add_comment,
        delete_comment,
        list_comments,
        reply_comment,
        set_comment_status,
    )

    fig2 = showcase_space / "fig2_store_promo.gloss"
    wdir = tmp_path / "cmt_work"

    # Guardrail: refusing writes inside read-only .gloss/
    bad = add_comment(fig2, "illegal", work_dir=fig2)
    assert bad["ok"] is False
    assert bad["error_code"] == "ERR_MUTATE_READONLY_CRYSTAL"

    # Empty comment fails loudly
    empty = add_comment(fig2, "   ", work_dir=wdir)
    assert empty["ok"] is False
    assert empty["error_code"] == "ERR_EMPTY_COMMENT"

    # Add two spatial comments (point/element + region box)
    c1 = add_comment(
        fig2,
        "S47 为什么促销高但评分低？",
        author="user",
        anchor={"kind": "element", "point_pt": [310.5, 220.0], "entities": ["S47"], "element_ids": ["el_47"]},
        work_dir=wdir,
    )
    assert c1["ok"] is True
    assert c1["comment"]["comment_id"] == "C1"
    assert c1["comment"]["number"] == 1
    assert c1["open_count"] == 1

    c2 = add_comment(
        fig2,
        "右侧图例有点拥挤，能换 Nature 风格吗？",
        author="user",
        anchor={"kind": "region", "box_pt": [400, 80, 470, 200]},
        work_dir=wdir,
    )
    assert c2["ok"] is True
    assert c2["comment"]["comment_id"] == "C2"
    assert c2["open_count"] == 2

    # Reply + link artifact + auto-resolve via shorthand "#1"
    rep = reply_comment(
        fig2,
        "#1",
        "已核查 S47 原始行数据：并非配送仓问题，而是高峰排队拥堵导致。",
        author="agent",
        resolve=True,
        linked_artifacts=["queue-lens"],
        linked_views=["nature_clean"],
        work_dir=wdir,
    )
    assert rep["ok"] is True
    assert rep["comment"]["status"] == "resolved"
    assert rep["comment"]["linked_artifacts"] == ["queue-lens"]
    assert rep["comment"]["linked_views"] == ["nature_clean"]
    assert rep["open_count"] == 1

    # Filter open vs resolved
    ls_open = list_comments(fig2, status="open", work_dir=wdir)
    assert ls_open["count"] == 1
    assert ls_open["comments"][0]["comment_id"] == "C2"

    # Export Living HTML and verify offline read_comments works
    living_html = tmp_path / "fig2_with_comments.gloss.html"
    exp = export_living_unit(fig2, out_html_path=living_html, work_dir=wdir, project_dir=showcase_space)
    assert exp["ok"] is True
    assert exp["embedded_comments"] == 2

    off_ls = list_comments(living_html, status="all")
    assert off_ls["ok"] is True
    assert off_ls["count"] == 2
    assert off_ls["resolved_count"] == 1

    # Reopen, CLI list/add/reply/resolve/rm, and SessionStart hook preview
    assert set_comment_status(fig2, "C1", status="open", work_dir=wdir)["ok"] is True
    assert delete_comment(fig2, "C2", work_dir=wdir)["remaining_count"] == 1

    # Default work_dir on showcase_space + project-wide list + SessionStart hook surface
    assert cli_main(["comment", "add", str(fig2), "--body", "CLI 测试批注", "--entities", "S47,S48", "--point", "120,90"]) == 0
    capsys.readouterr()

    proj_ls = list_comments(showcase_space, status="open")
    assert proj_ls["scope"] == "project"
    assert proj_ls["open_count"] >= 1

    hk = run_session_start_hook(showcase_space)
    assert "open_comments=" in hk["digest"]
    assert "CLI 测试批注" in hk["digest"]

    assert cli_main(["comment", "reply", str(fig2), "--id", "1", "--body", "CLI 已处理", "--resolve"]) == 0
    capsys.readouterr()
    assert cli_main(["comment", "rm", str(fig2), "--id", "1"]) == 0
    capsys.readouterr()


def test_canvas_edits_persistence_guard_and_living_html(
    showcase_space: Path, tmp_path: Path
) -> None:
    from gloss_tools import read_workspace, save_canvas_edits

    fig2 = showcase_space / "fig2_store_promo.gloss"
    wdir = tmp_path / "edits_work"

    # Guardrail: refuse writes inside read-only .gloss/
    bad = save_canvas_edits(fig2, {"textOffsets": {"el_1": {"dx": 10, "dy": -5}}}, work_dir=fig2)
    assert bad["ok"] is False
    assert bad["error_code"] == "ERR_MUTATE_READONLY_CRYSTAL"

    # Persist vector edits (offsets, overrides, italic/serif/leader styles, translations, callouts)
    edit_doc = {
        "activeViewId": "__original__",
        "textOffsets": {"el_1": {"dx": 14.5, "dy": -8.25}},
        "textOverrides": {"el_1": "Polished Title"},
        "textStyles": {"el_1": {"fontSize": 13.0, "fontStyle": "italic", "fontFamily": "serif", "leader": True}},
        "translations": {"ROI": "投资回报率"},
        "translationActive": False,
        "callouts": [{"id": "co_1", "elementId": "el_47", "anchorX": 100, "anchorY": 120, "labelX": 140, "labelY": 90, "text": "Key store"}],
    }
    res = save_canvas_edits(fig2, edit_doc, work_dir=wdir)
    assert res["ok"] is True
    assert (wdir / "canvas_edits.json").is_file()

    # Reload via read_workspace
    ws = read_workspace(fig2, work_dir=wdir)
    assert ws["canvas_edits"]["textOverrides"]["el_1"] == "Polished Title"
    assert ws["canvas_edits"]["textStyles"]["el_1"]["leader"] is True

    # Verify Living HTML round-trip embeds canvas_edits inside workspace
    living_html = tmp_path / "fig2_edits.gloss.html"
    exp = export_living_unit(fig2, out_html_path=living_html, work_dir=wdir, project_dir=showcase_space)
    assert exp["ok"] is True
    html_text = living_html.read_text(encoding="utf-8")
    assert "Polished Title" in html_text
    assert '"leader": true' in html_text or '"leader":true' in html_text


def test_agent_first_capture_live_selection_hook_and_rules(
    showcase_space: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from gloss_tools import (
        capture_r_figure,
        check_r_gloss_environment,
        generate_agent_rules,
        read_live_selection,
        run_user_prompt_hook,
        save_live_selection,
        submit_agent_inbox,
    )

    # 1. Hook config now wires both SessionStart and UserPromptSubmit
    hk_cfg = generate_hook_config(client="claude-code")
    assert "SessionStart" in hk_cfg["config"]["hooks"]
    assert "UserPromptSubmit" in hk_cfg["config"]["hooks"]

    # 2. Standing Agent rules generation + idempotent write
    cursor_rule = tmp_path / ".cursor" / "rules" / "gloss-figures.mdc"
    r_cur = generate_agent_rules(client="cursor", write_path=cursor_rule)
    assert r_cur["ok"] is True
    assert "alwaysApply: true" in cursor_rule.read_text(encoding="utf-8")
    assert "gloss_capture" in cursor_rule.read_text(encoding="utf-8")

    claude_md = tmp_path / "CLAUDE.md"
    claude_md.write_text("# Project Notes\n", encoding="utf-8")
    assert cli_main(["rules", "--client", "claude-code", "--write", str(claude_md)]) == 0
    capsys.readouterr()
    assert cli_main(["rules", "--client", "claude-code", "--write", str(claude_md)]) == 0
    capsys.readouterr()
    md_text = claude_md.read_text(encoding="utf-8")
    assert md_text.count("## Scientific Figure Default Protocol (Gloss)") == 1

    # 3. Live Canvas selection persistence + read-only guard + UserPromptSubmit hook
    clean_space = tmp_path / "live_space"
    clean_space.mkdir()
    fig_copy = clean_space / "fig2_store_promo.gloss"
    shutil.copytree(showcase_space / "fig2_store_promo.gloss", fig_copy)

    # Silent before any selection, inbox request, or open comment
    up_empty = run_user_prompt_hook(clean_space)
    assert up_empty["found"] is False
    assert up_empty["digest"] == ""

    # Guardrail: refuse writing inside immutable .gloss/
    bad_sel = save_live_selection(fig_copy, entities=["S47"], work_dir=fig_copy)
    assert bad_sel["ok"] is False
    assert bad_sel["error_code"] == "ERR_MUTATE_READONLY_CRYSTAL"

    # Save live selection + inbox request -> UserPromptSubmit hook emits compact context
    saved = save_live_selection(fig_copy, entities=["S47", "S48"], brushed_count=2)
    assert saved["ok"] is True
    assert read_live_selection(fig_copy)["selection"]["entities"] == ["S47", "S48"]
    submit_agent_inbox(fig_copy, prompt="查查这两个异常门店", entities=["S47", "S48"])

    up_hit = run_user_prompt_hook(clean_space)
    assert up_hit["found"] is True
    assert "<gloss_canvas_context>" in up_hit["digest"]
    assert "S47, S48" in up_hit["digest"]
    assert "查查这两个异常门店" in up_hit["digest"]

    assert cli_main(["hook", "user-prompt", str(clean_space), "--raw"]) == 0
    assert "<gloss_canvas_context>" in capsys.readouterr().out

    # Doctor reports r_gloss check without breaking Python core ok
    doc = run_doctor(clean_space)
    assert doc["ok"] is True
    assert "r_gloss" in doc["checks"]

    # 4. R capture loud validation + real R roundtrip when R + gloss are installed
    bad_cap = capture_r_figure(tmp_path / "empty.gloss")
    assert bad_cap["ok"] is False
    assert bad_cap["error_code"] == "ERR_MISSING_R_INPUT"

    r_env = check_r_gloss_environment()
    if r_env["ok"] and r_env.get("ggplot2_installed"):
        out_bundle = tmp_path / "captured_mtcars.gloss"
        cap_res = capture_r_figure(
            out_bundle,
            r_code="library(ggplot2); p <- ggplot(mtcars, aes(wt, mpg, color = factor(cyl))) + geom_point() + ylim(15, 30); p",
            export_html=True,
        )
        assert cap_res["ok"] is True
        assert cap_res["engine"] == "ggplot"
        assert (out_bundle / "asset-map.json").is_file()
        assert cap_res["html_path"] and Path(cap_res["html_path"]).is_file()
        assert any("silently omitted" in msg for msg in cap_res["alerts_summary"])


