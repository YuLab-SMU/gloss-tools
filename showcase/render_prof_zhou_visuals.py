#!/usr/bin/env python3
"""Capture 100% real, unvarnished UI/UX/Copy/Workflow friction screenshots for Story 3 (Prof. Zhou Red-Team Critique).

Outputs to docs/stories/assets/prof_zhou/:
  - fig00_critique_map.png
  - scene01_jargon_and_bloat.png       (Ops-console jargon + truncated topbar breadcrumbs)
  - scene02_buried_view_switcher.png   (Author polish bar steals top dock; no topbar view switcher; icon-only toolbar)
  - scene03_table_bug_and_noise.png    (7 raw/built_layer tabs + real keystroke focus-loss bug in drawer.js:847)
  - scene04_stamp_stage_squeeze.png    (1024px laptop viewport: 2-fig split + drawer + dock squeezes charts into postage stamps)
  - scene05_offline_comment_deadend.png (Real file:// offline .gloss.html mode: tells advisor to 'go back to Agent chat'!)
  - scene06_green_shield_illusion.png  ('全部通过 PASS / 数据锁定 Δ=0.000pt' modal creating false scientific-truth halo)
"""

from __future__ import annotations

import base64
import html
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS_ZHOU = ROOT / "docs" / "stories" / "assets" / "prof_zhou"
CHROME_EXEC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def _start_gloss_server(project_dir: Path) -> tuple[subprocess.Popen[str], str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "packages" / "engine" / "src")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "gloss_tools.cli",
            "open",
            str(project_dir),
            "--host",
            "127.0.0.1",
            "--port",
            "0",
            "--no-browser",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    assert proc.stdout is not None
    line = proc.stdout.readline().strip()
    if not line:
        err = proc.stderr.read() if proc.stderr else ""
        raise RuntimeError(f"Failed to start gloss server: {err}")
    return proc, str(json.loads(line)["url"])


def _sdk(page: Page, cmd: str, payload: dict[str, Any] | None = None) -> None:
    page.evaluate(
        "([c, p]) => window.postMessage({type: 'gloss-sdk-cmd', cmd: c, payload: p || {}}, '*')",
        [cmd, payload or {}],
    )
    page.wait_for_timeout(320)


def _click_dock_tab(page: Page, tab_id: str) -> None:
    btn = page.locator(f'[data-dock-tab="{tab_id}"]')
    if btn.count() > 0:
        btn.first.click()
        page.wait_for_timeout(280)


def _click_inspect_sub(page: Page, label_contains: str) -> None:
    btn = page.locator("#dock-scroll button.chip", has_text=label_contains)
    if btn.count() > 0:
        btn.first.click()
        page.wait_for_timeout(300)


def _set_drawer(page: Page, want_open: bool) -> None:
    slot = page.locator("#drawer-slot")
    if slot.is_visible() != want_open:
        tog = page.locator("#btn-toggle-drawer")
        if tog.is_visible():
            tog.click()
            page.wait_for_timeout(280)


def _close_modal_if_open(page: Page) -> None:
    if page.locator("#modal-backdrop").is_visible():
        cbtn = page.locator("#btn-modal-close")
        if cbtn.is_visible():
            cbtn.click()
            page.wait_for_timeout(180)


def _render_html_to_png(browser: Browser, html_str: str, out_path: Path, width: int, height: int) -> None:
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
    p = ctx.new_page()
    p.set_content(html_str, wait_until="load")
    p.wait_for_timeout(200)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    p.screenshot(path=str(out_path))
    ctx.close()


def _critique_map_html() -> str:
    cards = [
        ("① 用词与心智黑话", "P0 · 命名与文案", "满屏「认识论账本」「受契约签核视图」「Data-Rail」「持久化产物」「实体寻址」——把科研看图软件写成了分布式数据库运维后台。"),
        ("② 角色混杂与功能藏匿", "P0 · 信息架构", "导师最常用的「切原图/色盲版」藏在「检视 → 信任与视图」三级菜单；右侧黄金位置却常驻学生修图用的「一键智能避让防重叠」。"),
        ("③ 离线审阅死胡同", "P0 · 协作闭环", "学生发来 18 MB 离线 HTML；导师没有 Agent 聊天框，界面却提示「回你的 Agent 聊天框说看看批注」；批注完还得重下 18 MB 回传。"),
        ("④ 查数失灵与表名裸奔", "P0 · 核心交互 Bug", "数据表裸奔 6 个 built_layer1..6；搜索框每敲一个字母就触发 renderDock() 整块重绘导致光标丢失；点实体只给蓝药丸不给核心数值！"),
        ("⑤ 窄屏「邮票化」挤压", "P1 · 视觉与布局", "顶栏目录与图名截成 ...；底部 6 枚纯图标无文字按钮强迫背 M/B/C/⌘K 快捷键；14 寸笔记本并排开抽屉，主图压成邮票。"),
        ("⑥ 绿盾牌「伪可信」幻觉", "P1 · 学术严谨边界", "Δ=0.000pt 仅代表「坐标未被手拖偏」，不代表分组、P 值或实验没造假；亮出绿色「全部通过 / 数据锁定」极易误导学生与外行。"),
    ]
    cards_html = "".join(
        f"""
        <div class="c-card">
          <div class="c-top"><span class="c-t">{html.escape(t)}</span><span class="c-tag">{html.escape(sev)}</span></div>
          <div class="c-d">{html.escape(d)}</div>
        </div>
        """
        for t, sev, d in cards
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 24px 28px; width: 1400px; height: 490px;
    background: #faf7f5;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Inter", sans-serif;
    color: #1c1917;
  }}
  .hdr {{ display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 18px; }}
  .h-t {{ font-size: 21px; font-weight: 800; color: #7f1d1d; }}
  .h-s {{ font-size: 13.5px; color: #57534e; margin-top: 4px; }}
  .pill {{
    background: #fef2f2; border: 1.5px solid #fca5a5; color: #991b1b;
    font-size: 12.5px; font-weight: 700; padding: 6px 14px; border-radius: 999px;
  }}
  .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }}
  .c-card {{
    background: #ffffff; border: 1.5px solid #fecaca; border-top: 4px solid #b91c1c;
    border-radius: 12px; padding: 15px 16px;
    box-shadow: 0 4px 14px rgba(127, 29, 29, 0.05);
  }}
  .c-top {{ display: flex; justify-content: space-between; align-items: center; gap: 6px; margin-bottom: 8px; }}
  .c-t {{ font-size: 14.5px; font-weight: 800; color: #1c1917; }}
  .c-tag {{
    background: #fee2e2; color: #991b1b; font-size: 10.8px; font-weight: 700;
    padding: 2px 8px; border-radius: 99px; white-space: nowrap;
  }}
  .c-d {{ font-size: 12.6px; color: #44403c; line-height: 1.55; }}
</style></head>
<body>
  <div class="hdr">
    <div>
      <div class="h-t">博导 30 分钟实测 gloss 体验诊断图：光鲜宣传背后的 6 道现实裂痕</div>
      <div class="h-s">周明远教授（肿瘤免疫博导 · 顶刊审稿人）直击真实 UI、交互逻辑、文案用词与科研审阅闭环</div>
    </div>
    <div class="pill">红队实机体检 · 100% 实码复现</div>
  </div>
  <div class="grid">{cards_html}</div>
</body></html>
"""


def _compose_redteam_dual_html(spec: dict[str, Any], right_png_bytes: bytes) -> str:
    b64 = base64.b64encode(right_png_bytes).decode("ascii")
    e = html.escape

    msgs_html = []
    for m in spec["messages"]:
        role = m["role"]
        if role == "prof":
            msgs_html.append(
                f"""
                <div class="bubble prof-b">
                  <div class="b-hdr">
                    <span class="avatar p-av">周</span>
                    <span class="b-name">{e(m.get('author', '周明远教授 (博导 / 审稿人)'))}</span>
                    <span class="b-time">{e(m.get('time', ''))}</span>
                  </div>
                  <div class="b-txt">{e(m['text'])}</div>
                </div>
                """
            )
        elif role == "student":
            body_lines = "<br/>".join(e(ln) for ln in m["text"].split("\n"))
            msgs_html.append(
                f"""
                <div class="bubble stu-b">
                  <div class="b-hdr">
                    <span class="avatar s-av">林</span>
                    <span class="b-name">{e(m.get('author', '林默 (博士生 / 汇报者)'))}</span>
                    <span class="b-time">{e(m.get('time', ''))}</span>
                  </div>
                  <div class="b-txt">{body_lines}</div>
                </div>
                """
            )
        elif role == "evidence":
            lines = "".join(f'<div class="ev-line">! {e(ln)}</div>' for ln in m["items"])
            msgs_html.append(
                f"""
                <div class="bubble ev-b">
                  <div class="ev-hdr">REAL UI / CODE AUDIT EVIDENCE (实机取证)</div>
                  {lines}
                </div>
                """
            )
        elif role == "verdict":
            msgs_html.append(
                f"""
                <div class="bubble verd-b">
                  <div class="v-hdr">✕ 博导挑刺批语</div>
                  <div class="v-txt">{e(m['text'])}</div>
                </div>
                """
            )

    # Optional crisp red-outline callout boxes over right screenshot (in percentage of shot-wrap image)
    callouts_html = ""
    for idx, co in enumerate(spec.get("callouts") or [], start=1):
        lbl_pos = co.get("pos", "top")
        lbl_cls = "co-lbl co-lbl-bot" if lbl_pos == "bottom" else ("co-lbl co-lbl-bot-r" if lbl_pos == "bottom-right" else "co-lbl")
        callouts_html += (
            f'<div class="co-box" style="left:{co["x"]}%;top:{co["y"]}%;width:{co["w"]}%;height:{co["h"]}%;">'
            f'<span class="{lbl_cls}">{idx}. {e(co["label"])}</span></div>'
        )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 0;
    width: 1640px; height: 920px;
    background: #140d0e;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Inter", sans-serif;
    color: #f5f5f4;
    display: flex; flex-direction: column;
    overflow: hidden;
  }}
  .top-chrome {{
    height: 54px; padding: 0 22px;
    display: flex; align-items: center; justify-content: space-between;
    background: #1c1113; border-bottom: 1px solid #3f2024;
  }}
  .tc-left {{ display: flex; align-items: center; gap: 14px; }}
  .dots {{ display: flex; gap: 7px; }}
  .dot {{ width: 11px; height: 11px; border-radius: 50%; }}
  .d-r {{ background: #ff5f57; }} .d-y {{ background: #febc2e; }} .d-g {{ background: #28c840; }}
  .step-pill {{
    background: #b91c1c; color: #fee2e2; font-weight: 800; font-size: 12.5px;
    padding: 4px 12px; border-radius: 999px; letter-spacing: 0.2px;
  }}
  .top-title {{ font-size: 15.5px; font-weight: 700; color: #fafaf9; }}
  .status-pill {{
    border: 1px solid #991b1b; background: rgba(220, 38, 38, 0.16);
    color: #fca5a5; font-size: 12px; font-weight: 700;
    padding: 5px 14px; border-radius: 999px;
    display: flex; align-items: center; gap: 7px;
  }}
  .s-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #ef4444; }}
  .workspace {{
    flex: 1; display: grid; grid-template-columns: 510px 1fr;
    gap: 16px; padding: 14px 18px 16px 18px; min-height: 0;
  }}
  .pane-left {{
    background: #191315; border: 1px solid #3b262a; border-radius: 14px;
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .pane-hdr {{
    height: 44px; padding: 0 14px;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    border-bottom: 1px solid #332024; background: #221619; white-space: nowrap;
  }}
  .ph-badge-a {{
    background: #991b1b; color: #fee2e2; font-size: 11.5px; font-weight: 700;
    padding: 3px 9px; border-radius: 99px; margin-right: 8px;
  }}
  .ph-title {{ font-size: 13px; font-weight: 700; color: #fafaf9; }}
  .ph-sub {{ font-size: 11.2px; color: #a8a29e; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .chat-scroll {{
    flex: 1; padding: 14px; display: flex; flex-direction: column; gap: 11px; overflow: hidden;
  }}
  .bubble {{ border-radius: 11px; padding: 11px 13px; font-size: 12.8px; line-height: 1.56; }}
  .prof-b {{ background: #29181b; border: 1px solid #6b252c; }}
  .stu-b {{ background: #1c1d24; border: 1px solid #323647; }}
  .b-hdr {{ display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .avatar {{
    width: 22px; height: 22px; border-radius: 50%; font-size: 10.8px; font-weight: 800;
    display: inline-flex; align-items: center; justify-content: center;
  }}
  .p-av {{ background: #dc2626; color: #fff; }}
  .s-av {{ background: #475569; color: #fff; }}
  .b-name {{ font-weight: 700; font-size: 12.2px; color: #fafaf9; }}
  .b-time {{ margin-left: auto; font-size: 11px; color: #a8a29e; }}
  .b-txt {{ color: #e7e5e4; }}
  .ev-b {{
    background: #140f10; border: 1px solid #7f1d1d;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.2px;
    padding: 9px 12px;
  }}
  .ev-hdr {{ color: #f87171; font-weight: 700; font-size: 10.6px; margin-bottom: 5px; letter-spacing: 0.4px; }}
  .ev-line {{ color: #fcd34d; line-height: 1.54; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .verd-b {{
    background: rgba(220, 38, 38, 0.11); border: 1px solid rgba(248, 113, 113, 0.36);
    margin-top: auto;
  }}
  .v-hdr {{ color: #fca5a5; font-weight: 800; font-size: 11.8px; margin-bottom: 4px; }}
  .v-txt {{ color: #fee2e2; font-size: 12.2px; line-height: 1.5; }}
  .pane-right {{
    background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 14px;
    display: flex; flex-direction: column; overflow: hidden; color: #0f172a;
  }}
  .pane-hdr-r {{
    height: 44px; padding: 0 16px;
    display: flex; align-items: center; justify-content: space-between;
    background: #fef2f2; border-bottom: 1px solid #fecaca;
  }}
  .ph-badge-b {{
    background: #991b1b; color: #fee2e2; font-size: 11.5px; font-weight: 700;
    padding: 3px 9px; border-radius: 99px; margin-right: 8px;
  }}
  .ph-title-r {{ font-size: 13px; font-weight: 700; color: #7f1d1d; }}
  .url-pill {{
    background: #ffffff; border: 1px solid #fca5a5; border-radius: 999px;
    padding: 3px 14px; font-size: 11.5px; color: #7f1d1d;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .shot-wrap {{
    flex: 1; padding: 8px 10px 4px 10px; background: #eef2f6;
    display: flex; align-items: center; justify-content: center; overflow: hidden;
  }}
  .shot-inner {{
    position: relative; width: 100%; height: 100%;
    border-radius: 9px; border: 1px solid #cbd5e1; overflow: hidden;
    box-shadow: 0 3px 12px rgba(15, 23, 42, 0.06);
  }}
  .shot-inner img {{
    width: 100%; height: 100%; object-fit: fill; display: block;
  }}
  .co-box {{
    position: absolute;
    border: 2.5px solid #dc2626;
    border-radius: 6px;
    background: rgba(220, 38, 38, 0.07);
    box-shadow: 0 0 0 2px rgba(255,255,255,0.7);
    pointer-events: none;
  }}
  .co-lbl {{
    position: absolute; top: -23px; left: -2px;
    background: #dc2626; color: #ffffff;
    font-size: 11px; font-weight: 800; padding: 2px 7px; border-radius: 4px;
    white-space: nowrap; box-shadow: 0 2px 6px rgba(0,0,0,0.22);
  }}
  .co-lbl-bot {{ top: auto; bottom: -23px; left: -2px; }}
  .co-lbl-bot-r {{ top: auto; bottom: -23px; left: auto; right: -2px; }}
  .r-caption {{
    height: 34px; padding: 0 16px;
    display: flex; align-items: center;
    background: #fff5f5; border-top: 1px solid #fecaca;
    font-size: 12px; font-weight: 700; color: #7f1d1d;
  }}
</style>
</head>
<body>
  <div class="top-chrome">
    <div class="tc-left">
      <div class="dots"><span class="dot d-r"></span><span class="dot d-y"></span><span class="dot d-g"></span></div>
      <span class="step-pill">{e(spec['step_badge'])}</span>
      <span class="top-title">{e(spec['top_title'])}</span>
    </div>
    <div class="status-pill"><span class="s-dot"></span><span>{e(spec['status_pill'])}</span></div>
  </div>
  <div class="workspace">
    <div class="pane-left">
      <div class="pane-hdr">
        <div><span class="ph-badge-a">质询现场</span><span class="ph-title">{e(spec['left_title'])}</span></div>
        <span class="ph-sub">Red-Team UX Audit</span>
      </div>
      <div class="chat-scroll">{''.join(msgs_html)}</div>
    </div>
    <div class="pane-right">
      <div class="pane-hdr-r">
        <div><span class="ph-badge-b">实机证物</span><span class="ph-title-r">Gloss 真实运行界面（未做任何美化掩饰）</span></div>
        <span class="url-pill">{e(spec['url_label'])}</span>
      </div>
      <div class="shot-wrap">
        <div class="shot-inner">
          <img src="data:image/png;base64,{b64}" alt="Gloss Live Flaw Screenshot"/>
          {callouts_html}
        </div>
      </div>
      <div class="r-caption">{e(spec['right_caption'])}</div>
    </div>
  </div>
</body>
</html>
"""


def main() -> None:
    ASSETS_ZHOU.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        launch_kwargs: dict[str, Any] = {"headless": True}
        if Path(CHROME_EXEC).exists():
            launch_kwargs["executable_path"] = CHROME_EXEC
        browser = pw.chromium.launch(**launch_kwargs)
        try:
            _render_html_to_png(browser, _critique_map_html(), ASSETS_ZHOU / "fig00_critique_map.png", 1400, 490)

            # Live server 1: HCC project
            p_hcc, url_hcc = _start_gloss_server(ROOT / "showcase" / "output_hcc_story")
            try:
                # --- Scene 1: Ops-console jargon inside 检视 -> 信任与视图 + truncated breadcrumbs ---
                ctx = browser.new_context(viewport={"width": 1120, "height": 760}, device_scale_factor=2)
                page = ctx.new_page()
                page.goto(url_hcc, wait_until="domcontentloaded")
                page.wait_for_timeout(550)
                _set_drawer(page, False)
                _sdk(page, "focusFigure", {"figureId": "c4_tcell_myeloid_vert", "pin": False})
                _click_dock_tab(page, "inspect")
                _click_inspect_sub(page, "信任与视图")
                s1_bytes = page.screenshot()

                # --- Scene 2: Buried view switcher + author polish bar dominating top dock + icon-only bottom bar ---
                _sdk(page, "focusFigure", {"figureId": "c2_bulk240_raster_heatmap", "pin": False})
                _click_dock_tab(page, "inspect")
                _click_inspect_sub(page, "当前选中")
                s2_bytes = page.screenshot()

                # --- Scene 6: Trust modal green-shield illusion ('全部通过 PASS / Δ=0.000pt') ---
                _sdk(page, "focusFigure", {"figureId": "c1_oncoprint_landscape", "pin": False})
                _sdk(page, "setView", {"viewId": "cc_double_cb"})
                page.locator("#btn-trust-modal").click()
                page.wait_for_timeout(300)
                s6_bytes = page.screenshot()
                _close_modal_if_open(page)
                ctx.close()

                # --- Scene 4: Realistic 14-inch laptop split / narrow 1024px viewport postage-stamp squeeze! ---
                ctx_narrow = browser.new_context(viewport={"width": 1024, "height": 680}, device_scale_factor=2)
                pn = ctx_narrow.new_page()
                pn.goto(url_hcc, wait_until="domcontentloaded")
                pn.wait_for_timeout(550)
                _sdk(pn, "focusFigure", {"figureId": "c4_tcell_myeloid_vert", "pin": False})
                _sdk(pn, "focusFigure", {"figureId": "c4b_chen_pheatmap", "pin": True})
                _set_drawer(pn, True)
                _click_dock_tab(pn, "artifacts")
                s4_bytes = pn.screenshot()
                ctx_narrow.close()
            finally:
                p_hcc.terminate()
                p_hcc.wait(timeout=5)

            # Live server 2: H5N1 project -> Scene 3 (7 raw + built_layer1..6 tables + live keystroke focus loss!)
            p_h5, url_h5 = _start_gloss_server(ROOT / "showcase" / "output_h5n1_story")
            try:
                ctx3 = browser.new_context(viewport={"width": 1120, "height": 760}, device_scale_factor=2)
                p3 = ctx3.new_page()
                p3.goto(url_h5, wait_until="domcontentloaded")
                p3.wait_for_timeout(550)
                _set_drawer(p3, False)
                _sdk(p3, "focusFigure", {"figureId": "h1_h5n1_rect_tree", "pin": False})
                _click_dock_tab(p3, "inspect")
                _click_inspect_sub(p3, "数据表")
                # Trigger the REAL focus-loss bug by typing "A" into #inp-tbl-q and measuring activeElement!
                inp = p3.locator("#inp-tbl-q")
                inp.click()
                p3.keyboard.type("A")
                p3.wait_for_timeout(200)
                active_after = p3.evaluate("() => document.activeElement ? document.activeElement.tagName + '#' + document.activeElement.id : 'NONE'")
                print("REAL TABLE SEARCH FOCUS AFTER TYPING 1 CHAR:", active_after)
                s3_bytes = p3.screenshot()
                ctx3.close()
            finally:
                p_h5.terminate()
                p_h5.wait(timeout=5)

            # --- Scene 5: Real file:// offline .gloss.html dead-end comment UX! ---
            offline_html = (ROOT / "showcase" / "output_h5n1_story" / "h3_polar_multiring.gloss.html").resolve()
            ctx5 = browser.new_context(viewport={"width": 1120, "height": 760}, device_scale_factor=2)
            p5 = ctx5.new_page()
            p5.goto(offline_html.as_uri(), wait_until="domcontentloaded")
            p5.wait_for_timeout(600)
            _set_drawer(p5, False)
            # Switch to h1_h5n1_rect_tree (which has 0 comments) so the REAL empty-state copy telling advisor to "go back to Agent chat" shows verbatim!
            _sdk(p5, "focusFigure", {"figureId": "h1_h5n1_rect_tree", "pin": False})
            _click_dock_tab(p5, "comments")
            s5_bytes = p5.screenshot()
            ctx5.close()

            scenes = [
                (
                    "scene01_jargon_and_bloat.png",
                    s1_bytes,
                    {
                        "step_badge": "第一幕 1 / 6",
                        "top_title": "18 MB 离线大文件 + 满屏「运维后台黑话」：导师一打开就想关页面",
                        "status_pill": "P0 用词与体积问题 · 离线包达 18.0 MB",
                        "left_title": "周教授办公室 · 15:32",
                        "url_label": "output_hcc_story · 信任与视图子标签",
                        "right_caption": "红框实证：① 顶栏项目名与图名全部截成 ...  ② 右侧满屏「只读源图」「受契约签核视图」「认识论账本」「Data-Rail」黑话",
                        "callouts": [
                            {"x": 8.5, "y": 1.5, "w": 27.5, "h": 6.2, "label": "目录与图名全被截成 ...", "pos": "bottom"},
                            {"x": 67.0, "y": 17.5, "w": 31.8, "h": 54.0, "label": "运维黑话糊脸 (认识论/契约/Data-Rail)"},
                        ],
                        "messages": [
                            {
                                "role": "prof",
                                "time": "15:32",
                                "text": "林默，你微信发我这个叫 CancerCell_Revision 的网页怎么有 18 兆？手机根本打不开！好不容易拿电脑点开，右边这一堆『受契约签核视图』『认识论账本』『Data-Rail』『Capture ID』都是啥人话？我是审医学论文的博导，不是给云计算修数据库的运维！",
                            },
                            {
                                "role": "student",
                                "time": "15:33",
                                "text": "周老师，那个『受契约签核视图』就是排版改色后的版本，『认识论账本』是咱们的假说验证记录，『Data-Rail』意思是数据点坐标没被拉歪……",
                            },
                            {
                                "role": "evidence",
                                "items": [
                                    "CancerCell_Revision_HCC_Living_Unit.gloss.html = 18.0 MB",
                                    "drawer.js:894-935 暴露: Capture ID / Data-Rail / 受契约签核视图 / 认识论账本",
                                    "topbar 面包屑截断: output_hcc_stor... / Stacked...",
                                ],
                            },
                            {
                                "role": "verdict",
                                "text": "好工具绝不该让用户先背一本自造词典！连『配色版本』『核验记录』『坐标未偏移』都不会直说，就是典型开发者自嗨。",
                            },
                        ],
                    },
                ),
                (
                    "scene02_buried_view_switcher.png",
                    s2_bytes,
                    {
                        "step_badge": "第二幕 2 / 6",
                        "top_title": "角色彻底混杂：导师只想切个图版看色盲稿，却满眼都是「修图工具」和无字图标",
                        "status_pill": "P0 信息架构倒置 · 视图切换藏在三级菜单",
                        "left_title": "周教授办公室 · 15:37",
                        "url_label": "c2_bulk240_raster_heatmap.gloss (默认首屏)",
                        "right_caption": "红框实证：① 黄金首屏常驻学生修图按钮与 .gloss.work 路径  ② 底部 6 枚纯图标无文字按钮 + 下划线文件名",
                        "callouts": [
                            {"x": 67.0, "y": 17.5, "w": 31.8, "h": 19.5, "label": "导师首屏被迫看修图按钮与JSON路径"},
                            {"x": 1.5, "y": 91.2, "w": 63.0, "h": 7.0, "label": "代码文件名 + 6枚无文字纯图标"},
                        ],
                        "messages": [
                            {
                                "role": "prof",
                                "time": "15:37",
                                "text": "你说给审稿人做了『聚光灯版』和『色盲版』让我挑，我眼睛扫遍整个顶栏和画布，切换版本的按钮在哪？！右边最显眼的一块蓝色大按钮居然叫『一键智能避让防重叠』，底下还写着什么 canvas_edits.json——我又不当美工，干嘛一进来就糊我一脸？",
                            },
                            {
                                "role": "student",
                                "time": "15:38",
                                "text": "老师，切换版本要您先点右边『检视』，再点第四个小标签『信任与视图』往下滑……或者您按键盘 ⌘K 搜索也行。",
                            },
                            {
                                "role": "evidence",
                                "items": [
                                    "视图切换器深埋在 检视 -> 信任与视图 (三级入口, 顶栏无入口)",
                                    "底部工具条 6 枚纯图标按钮无文字标签，依赖背诵 M / B / C / ⌘K",
                                    "对象切换条显示 c2_bulk240_raster_heati 而非 Figure 1B",
                                ],
                            },
                            {
                                "role": "verdict",
                                "text": "作者编辑模式和导师/审稿人阅读模式混成一锅粥！把最常用的「切换视图」藏进三级菜单，是典型的设计师没做过真实用户测试。",
                            },
                        ],
                    },
                ),
                (
                    "scene03_table_bug_and_noise.png",
                    s3_bytes,
                    {
                        "step_badge": "第三幕 3 / 6",
                        "top_title": "实机抓到硬核 UX Bug：7 个神秘 built_layer 刷屏，数据表搜索框敲 1 个字就丢焦点！",
                        "status_pill": "P0 交互实锤 Bug · drawer.js:847 键入即失焦",
                        "left_title": "周教授办公室 · 15:43",
                        "url_label": "h1_h5n1_rect_tree.gloss · 数据表子标签",
                        "right_caption": "红框实证：① 裸奔 6 个 R 内部 built_layer1..6 表名  ② 搜索框刚打一个字母 'A'，整栏重绘导致输入光标直接丢失！",
                        "callouts": [
                            {"x": 67.0, "y": 17.5, "w": 31.8, "h": 8.5, "label": "裸奔 6 个 R 内部 built_layer 表"},
                            {"x": 67.0, "y": 26.8, "w": 31.8, "h": 6.2, "label": "真Bug: 敲1个字母 'A' 光标立即失焦!", "pos": "bottom"},
                        ],
                        "messages": [
                            {
                                "role": "prof",
                                "time": "15:43",
                                "text": "行，我不改图，我查表总行吧？点开『数据表』怎么冒出 built_layer1 到 built_layer6 六个天书一样的表？最离谱的是我想在过滤框里搜 A/human，刚敲了一个字母 A，输入光标居然没了，后面全打空了！",
                            },
                            {
                                "role": "student",
                                "time": "15:44",
                                "text": "啊？！（凑近一看）还真是……每敲一个字它就重绘一次整个右侧栏，把输入框销毁重建了……而且 _row_id、parent、node、angle 这些 R 内部坐标列也全印出来了。",
                            },
                            {
                                "role": "evidence",
                                "items": [
                                    "drawer.js:847 input事件调 renderDock() 清空 innerHTML -> 每敲1字丢焦点!",
                                    "实测 document.activeElement 敲 'A' 后立刻退化为 BODY#",
                                    "点选实体胶囊时不展示关键业务列，built_layer 内部表默认暴露给读者",
                                ],
                            },
                            {
                                "role": "verdict",
                                "text": "吹得天花乱坠的『交互查真值』，连最基础的表格搜索框都打不完一个单词！工程细节不打磨扎实，根本上不了审稿人的桌面。",
                            },
                        ],
                    },
                ),
                (
                    "scene04_stamp_stage_squeeze.png",
                    s4_bytes,
                    {
                        "step_badge": "第四幕 4 / 6",
                        "top_title": "14 寸笔记本实测翻车：多图并排 + 底部抽屉 + 右侧栏三面包夹，主图被压成「邮票」",
                        "status_pill": "P1 响应式与空间失衡 · 1024×680 办公屏实拍",
                        "left_title": "周教授办公室 · 15:49",
                        "url_label": "1024×680 常见笔记本视口 · 双图+抽屉+微件全开",
                        "right_caption": "红框实证：① 顶栏面包屑与搜索框严重截断  ② 四面边栏霸占超 60% 面积，中间两张核心热图缩成蚂蚁字邮票",
                        "callouts": [
                            {"x": 9.0, "y": 1.5, "w": 29.0, "h": 6.5, "label": "窄屏下顶栏图名截断成几个字母", "pos": "bottom"},
                            {"x": 1.5, "y": 18.5, "w": 62.5, "h": 36.0, "label": "核心双热图被夹扁成邮票，基因名全糊!"},
                        ],
                        "messages": [
                            {
                                "role": "prof",
                                "time": "15:49",
                                "text": "你们开发是不是全都对着 32 寸 4K 巨屏？我平时审稿就是 14 寸笔记本分屏！你把两张热图并排打开，再拉开下面那个语义图谱抽屉、右边挂着微件——你自己看看中间这两张核心热图，被挤得跟邮票一样大，基因名全糊成黑线！",
                            },
                            {
                                "role": "student",
                                "time": "15:50",
                                "text": "老师，您可以按 ] 键把右侧栏收起来，或者点叉关掉底部抽屉……",
                            },
                            {
                                "role": "evidence",
                                "items": [
                                    "1024×680 视口下：顶栏+右栏+底抽屉+底部对象条占据 >60% 屏幕面积",
                                    "打开双图并排时未自动折叠右侧微件栏，也未提供一键「专注看图全屏」",
                                    "热图密集标签在缩略态下可读性归零",
                                ],
                            },
                            {
                                "role": "verdict",
                                "text": "图表永远应该是绝对主角，边栏只能是配角！反客为主把科研图挤到看不清，不如让我拿 Preview 直接看矢量 PDF。",
                            },
                        ],
                    },
                ),
                (
                    "scene05_offline_comment_deadend.png",
                    s5_bytes,
                    {
                        "step_badge": "第五幕 5 / 6",
                        "top_title": "离线审阅的「假闭环」：博导电脑压根没有 Agent 聊天框，批注完了根本发不回去！",
                        "status_pill": "P0 审稿协作断链 · 离线 file:// 模式实拍",
                        "left_title": "周教授办公室 · 15:55",
                        "url_label": "file:///.../h3_polar_multiring.gloss.html (纯离线)",
                        "right_caption": "红框实证：纯离线网页竟提示导师「直接回你的 Agent 聊天框说看看批注」，且无轻量导出批注回传作者入口！",
                        "callouts": [
                            {"x": 67.0, "y": 25.0, "w": 31.8, "h": 28.0, "label": "离线态仍假定导师装了 Agent 聊天框!"},
                            {"x": 87.6, "y": 1.5, "w": 7.4, "h": 6.2, "label": "回传批注竟要重导 18MB HTML?", "pos": "bottom-right"},
                        ],
                        "messages": [
                            {
                                "role": "prof",
                                "time": "15:55",
                                "text": "最让我哭笑不得的是这里！我双击你发来的离线网页，点开『批注』准备提修改意见，它写着：『留完批注后，直接回你的 Agent 聊天框说“帮我看看图上的批注”即可』。我电脑上哪来的 Agent 聊天框？！而且我批注完怎么发回给你？",
                            },
                            {
                                "role": "student",
                                "time": "15:56",
                                "text": "呃……离线模式下，您需要点右上角黑色『导出』，再选『导出离线交互图』重新下载一个 18 兆的新 HTML 文件发回给我……",
                            },
                            {
                                "role": "evidence",
                                "items": [
                                    "drawer.js:230 离线模式未区分 liveServer=false，照样输出「回 Agent 聊天框」文案",
                                    "无「一键导出轻量审阅批注 (.json / Markdown，仅 2 KB)」功能",
                                    "审阅者关闭离线网页前无「未保存批注离开提醒」，极易白写 200 字意见",
                                ],
                            },
                            {
                                "role": "verdict",
                                "text": "把所有收图人都当成装了 Claude Code 的写代码学生——只要离开『一人一机本地跑』场景，师生异步审稿闭环当场断裂！",
                            },
                        ],
                    },
                ),
                (
                    "scene06_green_shield_illusion.png",
                    s6_bytes,
                    {
                        "step_badge": "第六幕 6 / 6",
                        "top_title": "博导最深的一刀：绿色盾牌「全部通过 / 数据锁定」正在制造危险的「伪科学可信幻觉」",
                        "status_pill": "核心理念拷问 · 绘图保真 ≠ 科学正确",
                        "left_title": "周教授办公室 · 16:02",
                        "url_label": "数据可信度与展示说明弹窗 (PASS · Δ=0.000pt)",
                        "right_caption": "红框实证：弹窗醒目显示「检查结论：全部通过 (PASS) / 数据锁定」，却未醒目申明「仅核验绘图几何，不担保统计方法与实验真伪」",
                        "callouts": [
                            {"x": 23.5, "y": 17.5, "w": 53.0, "h": 22.5, "label": "易误导为「科学结论全部通过」的绿盾牌!"},
                        ],
                        "messages": [
                            {
                                "role": "prof",
                                "time": "16:02",
                                "text": "最后说一句最重的话。你顶栏这个绿油油的『数据锁定 · Δ=0.000pt』，点开还写着『检查结论：全部通过 (PASS)』。它到底核验了什么？只是证明你没拿鼠标把散点拖歪！如果上游样本分组分错了、P 值挑了显著的画、甚至湿实验条带贴错了，它照样给你亮绿灯『全部通过』！",
                            },
                            {
                                "role": "student",
                                "time": "16:03",
                                "text": "周老师您说得对，其实文档里写过『不混淆生成事实与科学真理』，但在画布界面上确实只写了『全部通过』和『数据锁定』，而且一个 8 图课题目录就膨胀到 37 MB，只支持 R 还不兼容组里 Python 和 Prism 的图……",
                            },
                            {
                                "role": "evidence",
                                "items": [
                                    "shell.js:107 顶栏绿盾牌文案「数据锁定」易与「科学真值已认证」混淆",
                                    "drawer.js:1042 「全部通过 (PASS)」缺少「仅覆盖绘图几何与文件指纹」免责边界",
                                    "8 图项目占 37 MB (5 种伴生目录)；尚缺 Python/Prism 原生编译生态",
                                ],
                            },
                            {
                                "role": "verdict",
                                "text": "工具的价值在于消除低级错误，绝不能替科学判断盖『权威绿章』。把文案改谦逊、把审阅态做轻、把 Bug 修干净，我再来复测！",
                            },
                        ],
                    },
                ),
            ]

            for fname, png_b, spec in scenes:
                _render_html_to_png(browser, _compose_redteam_dual_html(spec, png_b), ASSETS_ZHOU / fname, 1640, 920)
        finally:
            browser.close()
    print("Rendered all 7 Prof. Zhou Red-Team Critique figures cleanly!")


if __name__ == "__main__":
    main()
