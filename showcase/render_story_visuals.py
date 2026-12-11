#!/usr/bin/env python3
"""Capture 100% live Gloss Canvas screenshots and render HiDPI Dual-Window Storyboard Figures.

Outputs:
  - docs/stories/assets/h5n1/fig00_h5n1_paradigm.png + scene01..scene06.png
  - docs/stories/assets/hcc/fig00_hcc_paradigm.png  + scene01..scene06.png
"""

from __future__ import annotations

import base64
import html
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS_H5N1 = ROOT / "docs" / "stories" / "assets" / "h5n1"
ASSETS_HCC = ROOT / "docs" / "stories" / "assets" / "hcc"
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
        raise RuntimeError(f"Failed to start gloss server for {project_dir}: {err}")
    meta = json.loads(line)
    return proc, str(meta["url"])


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


def _set_drawer(page: Page, want_open: bool) -> None:
    slot = page.locator("#drawer-slot")
    is_open = slot.is_visible()
    if is_open != want_open:
        tog = page.locator("#btn-toggle-drawer")
        if tog.is_visible():
            tog.click()
            page.wait_for_timeout(280)


def _close_modal_if_open(page: Page) -> None:
    bd = page.locator("#modal-backdrop")
    if bd.is_visible():
        cbtn = page.locator("#btn-modal-close")
        if cbtn.is_visible():
            cbtn.click()
            page.wait_for_timeout(180)


def _fit_zoom(page: Page) -> None:
    fit_btn = page.locator("#btn-zoom-fit")
    if fit_btn.is_visible():
        fit_btn.click()
        page.wait_for_timeout(220)


def _compose_dual_window_html(spec: dict[str, Any], right_png_bytes: bytes) -> str:
    b64 = base64.b64encode(right_png_bytes).decode("ascii")
    e = html.escape

    msgs_html = []
    for m in spec["messages"]:
        role = m["role"]
        if role == "user":
            msgs_html.append(
                f"""
                <div class="bubble user-b">
                  <div class="b-hdr">
                    <span class="avatar u-av">{e(m.get('badge', '我'))}</span>
                    <span class="b-name">{e(m['author'])}</span>
                    <span class="b-time">{e(m.get('time', ''))}</span>
                  </div>
                  <div class="b-txt">{e(m['text'])}</div>
                </div>
                """
            )
        elif role == "tools":
            lines = "".join(f'<div class="t-line">✓ {e(ln)}</div>' for ln in m["calls"])
            msgs_html.append(
                f"""
                <div class="bubble tool-b">
                  <div class="t-hdr">AGENT TOOL CALLS (CLI / MCP · GLOSS)</div>
                  {lines}
                </div>
                """
            )
        elif role == "agent":
            body_lines = "<br/>".join(e(ln) for ln in m["text"].split("\n"))
            msgs_html.append(
                f"""
                <div class="bubble ai-b">
                  <div class="b-hdr">
                    <span class="avatar ai-av">AI</span>
                    <span class="b-name">{e(m.get('author', 'AI 科研搭档 (基于 Gloss 对象空间)'))}</span>
                    <span class="b-time">{e(m.get('time', ''))}</span>
                  </div>
                  <div class="b-txt">{body_lines}</div>
                </div>
                """
            )
        elif role == "note":
            msgs_html.append(
                f"""
                <div class="bubble note-b">
                  <div class="n-hdr">✦ {e(m.get('title', '我的当场核验笔记'))}</div>
                  <div class="n-txt">{e(m['text'])}</div>
                </div>
                """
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
    background: #0b0f17;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Inter", sans-serif;
    color: #e6edf7;
    display: flex; flex-direction: column;
    overflow: hidden;
  }}
  .top-chrome {{
    height: 54px; padding: 0 22px;
    display: flex; align-items: center; justify-content: space-between;
    background: #0d121c; border-bottom: 1px solid #1e2636;
  }}
  .tc-left {{ display: flex; align-items: center; gap: 14px; }}
  .dots {{ display: flex; gap: 7px; }}
  .dot {{ width: 11px; height: 11px; border-radius: 50%; }}
  .d-r {{ background: #ff5f57; }} .d-y {{ background: #febc2e; }} .d-g {{ background: #28c840; }}
  .step-pill {{
    background: #1d4ed8; color: #dbeafe; font-weight: 700; font-size: 12.5px;
    padding: 4px 12px; border-radius: 999px; letter-spacing: 0.2px;
  }}
  .top-title {{ font-size: 15.5px; font-weight: 700; color: #f8fafc; }}
  .status-pill {{
    border: 1px solid #14532d; background: rgba(16, 185, 129, 0.11);
    color: #34d399; font-size: 12px; font-weight: 600;
    padding: 5px 14px; border-radius: 999px;
    display: flex; align-items: center; gap: 7px;
  }}
  .s-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #10b981; }}
  .workspace {{
    flex: 1; display: grid; grid-template-columns: 510px 1fr;
    gap: 16px; padding: 14px 18px 16px 18px; min-height: 0;
  }}
  .pane-left {{
    background: #111827; border: 1px solid #243044; border-radius: 14px;
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .pane-hdr {{
    height: 44px; padding: 0 14px;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    border-bottom: 1px solid #1f2a3c; background: #131c2e; white-space: nowrap;
  }}
  .ph-badge-a {{
    background: #1e3a8a; color: #93c5fd; font-size: 11.5px; font-weight: 700;
    padding: 3px 9px; border-radius: 99px; margin-right: 8px;
  }}
  .ph-title {{ font-size: 13px; font-weight: 700; color: #e2e8f0; }}
  .ph-sub {{ font-size: 11.5px; color: #64748b; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .chat-scroll {{
    flex: 1; padding: 14px; display: flex; flex-direction: column; gap: 11px; overflow: hidden;
  }}
  .bubble {{ border-radius: 11px; padding: 11px 13px; font-size: 12.8px; line-height: 1.56; }}
  .user-b {{ background: #182338; border: 1px solid #2b3b59; }}
  .ai-b {{ background: #131d2e; border: 1px solid #233148; }}
  .b-hdr {{ display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .avatar {{
    width: 22px; height: 22px; border-radius: 50%; font-size: 10.5px; font-weight: 800;
    display: inline-flex; align-items: center; justify-content: center;
  }}
  .u-av {{ background: #2563eb; color: #fff; }}
  .ai-av {{ background: #059669; color: #fff; }}
  .b-name {{ font-weight: 700; font-size: 12.2px; color: #f1f5f9; }}
  .b-time {{ margin-left: auto; font-size: 11px; color: #64748b; }}
  .b-txt {{ color: #dbe4f0; }}
  .tool-b {{
    background: #0c1320; border: 1px solid #1e3a5f;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.4px;
    padding: 9px 12px;
  }}
  .t-hdr {{ color: #60a5fa; font-weight: 700; font-size: 10.8px; margin-bottom: 5px; letter-spacing: 0.4px; }}
  .t-line {{ color: #34d399; line-height: 1.52; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .note-b {{
    background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.32);
    margin-top: auto;
  }}
  .n-hdr {{ color: #34d399; font-weight: 700; font-size: 11.8px; margin-bottom: 4px; }}
  .n-txt {{ color: #d1fae5; font-size: 12.2px; line-height: 1.5; }}
  .chat-input-bar {{
    height: 44px; margin: 0 12px 12px 12px; padding: 0 10px 0 14px;
    border-radius: 9px; background: #0d1320; border: 1px solid #222e42;
    display: flex; align-items: center; justify-content: space-between;
    color: #64748b; font-size: 11.8px;
  }}
  .send-btn {{
    background: #1d4ed8; color: #fff; font-size: 11.5px; font-weight: 600;
    padding: 4px 12px; border-radius: 6px;
  }}
  .pane-right {{
    background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 14px;
    display: flex; flex-direction: column; overflow: hidden; color: #0f172a;
  }}
  .pane-hdr-r {{
    height: 44px; padding: 0 16px;
    display: flex; align-items: center; justify-content: space-between;
    background: #f1f5f9; border-bottom: 1px solid #e2e8f0;
  }}
  .ph-badge-b {{
    background: #065f46; color: #d1fae5; font-size: 11.5px; font-weight: 700;
    padding: 3px 9px; border-radius: 99px; margin-right: 8px;
  }}
  .ph-title-r {{ font-size: 13px; font-weight: 700; color: #0f172a; }}
  .url-pill {{
    background: #ffffff; border: 1px solid #cbd5e1; border-radius: 999px;
    padding: 3px 14px; font-size: 11.5px; color: #334155;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .shot-wrap {{
    flex: 1; padding: 8px 10px 4px 10px; background: #eef2f6;
    display: flex; align-items: center; justify-content: center; overflow: hidden;
  }}
  .shot-wrap img {{
    width: 100%; height: 100%; object-fit: fill;
    border-radius: 9px; border: 1px solid #cbd5e1;
    box-shadow: 0 3px 12px rgba(15, 23, 42, 0.06);
  }}
  .r-caption {{
    height: 34px; padding: 0 16px;
    display: flex; align-items: center;
    background: #f8fafc; border-top: 1px solid #e2e8f0;
    font-size: 12px; font-weight: 600; color: #334155;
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
        <div style="overflow:hidden;text-overflow:ellipsis;"><span class="ph-badge-a">视窗 A</span><span class="ph-title">主 AI 对话窗口 ({e(spec['left_subtitle'])})</span></div>
        <span class="ph-sub">Claude Code · Antigravity</span>
      </div>
      <div class="chat-scroll">
        {''.join(msgs_html)}
      </div>
      <div class="chat-input-bar">
        <span>左窗用自然语言指挥与追问，右窗在 Gloss 里亲手点图、插钉、对比与验收…</span>
        <span class="send-btn">发送</span>
      </div>
    </div>
    <div class="pane-right">
      <div class="pane-hdr-r">
        <div><span class="ph-badge-b">视窗 B</span><span class="ph-title-r">Gloss 对象空间画布（本地真实实跑截屏）</span></div>
        <span class="url-pill">{e(spec['url_label'])}</span>
      </div>
      <div class="shot-wrap">
        <img src="data:image/png;base64,{b64}" alt="Gloss Live Canvas"/>
      </div>
      <div class="r-caption">{e(spec['right_caption'])}</div>
    </div>
  </div>
</body>
</html>
"""


def _render_html_to_png(browser: Browser, html_str: str, out_path: Path, width: int, height: int) -> None:
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
    p = ctx.new_page()
    p.set_content(html_str, wait_until="load")
    p.wait_for_timeout(200)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    p.screenshot(path=str(out_path))
    ctx.close()


def _paradigm_html(title: str, subtitle: str, old_title: str, old_items: list[str], new_title: str, new_items: list[tuple[str, str]], core_tag: str) -> str:
    e = html.escape
    old_li = "".join(f'<div class="old-item">✕ {e(x)}</div>' for x in old_items)
    new_cards = "".join(
        f'<div class="new-card"><div class="nc-t">{e(t)}</div><div class="nc-d">{e(d)}</div></div>'
        for t, d in new_items
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 24px 28px; width: 1400px; height: 470px;
    background: #f8fafc;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Inter", sans-serif;
    color: #0f172a;
  }}
  .hdr {{ margin-bottom: 18px; display: flex; justify-content: space-between; align-items: flex-end; }}
  .h-t {{ font-size: 21px; font-weight: 800; color: #0f172a; }}
  .h-s {{ font-size: 13.5px; color: #475569; margin-top: 4px; }}
  .maxim {{
    background: #eff6ff; border: 1px solid #bfdbfe; color: #1e40af;
    font-size: 12.5px; font-weight: 700; padding: 6px 14px; border-radius: 999px;
  }}
  .grid {{ display: grid; grid-template-columns: 430px 64px 1fr; align-items: stretch; height: 345px; }}
  .box-old {{
    background: #fff1f2; border: 1.5px solid #fecdd3; border-radius: 14px; padding: 18px 20px;
    display: flex; flex-direction: column; gap: 11px;
  }}
  .bo-hdr {{ font-size: 15px; font-weight: 800; color: #9f1239; margin-bottom: 2px; }}
  .old-item {{
    background: #ffffff; border: 1px solid #ffe4e6; border-radius: 9px;
    padding: 9px 12px; font-size: 12.8px; color: #881337; line-height: 1.45; font-weight: 500;
  }}
  .mid-arr {{ display: flex; align-items: center; justify-content: center; font-size: 26px; font-weight: 900; color: #2563eb; }}
  .box-new {{
    background: #ffffff; border: 2px solid #2563eb; border-radius: 14px; padding: 18px 22px;
    box-shadow: 0 8px 24px rgba(37, 99, 235, 0.08);
    display: flex; flex-direction: column; justify-content: space-between;
  }}
  .bn-hdr {{ display: flex; justify-content: space-between; align-items: center; }}
  .bn-t {{ font-size: 15.5px; font-weight: 800; color: #1e3a8a; }}
  .bn-tag {{ background: #dcfce7; color: #166534; font-size: 11.5px; font-weight: 700; padding: 3px 10px; border-radius: 99px; }}
  .cards {{ display: grid; grid-template-columns: 1fr 1fr; gap: 11px; margin-top: 12px; flex: 1; }}
  .new-card {{
    background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 10px; padding: 11px 14px;
    display: flex; flex-direction: column; justify-content: center;
  }}
  .nc-t {{ font-size: 13.5px; font-weight: 800; color: #0f172a; margin-bottom: 4px; }}
  .nc-d {{ font-size: 12.2px; color: #334155; line-height: 1.45; }}
</style></head>
<body>
  <div class="hdr">
    <div><div class="h-t">{e(title)}</div><div class="h-s">{e(subtitle)}</div></div>
    <div class="maxim">{e(core_tag)}</div>
  </div>
  <div class="grid">
    <div class="box-old">
      <div class="bo-hdr">{e(old_title)}</div>
      {old_li}
    </div>
    <div class="mid-arr">➔</div>
    <div class="box-new">
      <div class="bn-hdr"><span class="bn-t">{e(new_title)}</span><span class="bn-tag">只读 .gloss 硬核 × 宽活出口</span></div>
      <div class="cards">{new_cards}</div>
    </div>
  </div>
</body></html>
"""


def capture_h5n1_story(browser: Browser) -> None:
    ASSETS_H5N1.mkdir(parents=True, exist_ok=True)
    _render_html_to_png(
        browser,
        _paradigm_html(
            "从「扁平死进化树」到「左窗指挥 Agent ⇄ 右窗 Gloss 活进化树空间」",
            "林澈的 16 张 H5N1 跨物种耐药进化图：为什么 ggsave() 之后才是科研险情的开始？",
            "旧痛点：导出 PDF / 进 Illustrator 手修的四个大坑",
            [
                "组会追问单株毒株 IC50，只能切回 RStudio 翻表格肉眼找树枝",
                "多环 ggnewscale 改色盲配色，极易改了主图却漏改图例或误改常量柱",
                "viewClade 局部放大藏掉一半野鸟株却零提示，投稿极易漏写图注",
                "补测 2025 新毒株后内部整数 node 全漂移，先前精调排版全部作废",
            ],
            "新工作流：左窗自然语言调度 AI Agent ⇄ 右窗 Gloss 活进化树对象空间",
            [
                ("① 树枝与斜杠毒株可寻址", "StatTree 行血缘直连原表，WHO 毒株名 A/human/TX/18/2024 原子保护不碎裂"),
                ("② 多色阶图例双射门禁", "色盲单栏编译锁死比例尺与常量柱，极坐标射线避让，Δ = 0.000 pt"),
                ("③ 折叠与裁切高声披露", "严格区分 collapse() 结构折叠与 viewClade() 视口外隐藏，顶栏黄灯预警"),
                ("④ MRCA 支系锁与活图交付", "凭 clade_sha256 / MRCA 跨年无损重放新树，一键打包 .gloss.html 发合作者"),
            ],
            "核必须窄而硬 (.gloss/) · 出口必须宽而活 (.gloss.view / .gloss.work)",
        ),
        ASSETS_H5N1 / "fig00_h5n1_paradigm.png",
        1400,
        470,
    )

    proc, url = _start_gloss_server(ROOT / "showcase" / "output_h5n1_story")
    try:
        ctx = browser.new_context(viewport={"width": 1120, "height": 760}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(600)

        # Scene 1: Group meeting instant locate A/human/TX/18/2024 on Fig 1
        _close_modal_if_open(page)
        _set_drawer(page, False)
        _sdk(page, "focusFigure", {"figureId": "h1_h5n1_rect_tree", "pin": False})
        _sdk(page, "selectEntities", {"entities": ["A/human/TX/18/2024"]})
        _click_dock_tab(page, "inspect")
        _fit_zoom(page)
        s1_bytes = page.screenshot()

        # Scene 2: aplot 3-panel composite + region pin #1 resolved in Comments tab
        _sdk(page, "clearSelection", {})
        _sdk(page, "focusFigure", {"figureId": "h2_tree_ic50_aplot", "pin": False})
        _click_dock_tab(page, "comments")
        _fit_zoom(page)
        s2_bytes = page.screenshot()

        # Scene 3: Polar multi-ring ggnewscale switched to natcomm_single_cb colorblind-safe view!
        _sdk(page, "focusFigure", {"figureId": "h3_polar_multiring", "pin": False})
        _sdk(page, "setView", {"viewId": "natcomm_single_cb"})
        _click_dock_tab(page, "inspect")
        _fit_zoom(page)
        s3_bytes = page.screenshot()

        # Scene 4: viewClade local zoom triggering yellow topbar alert + Trust/Clip disclosure modal!
        _sdk(page, "focusFigure", {"figureId": "h4_viewclade_mammal", "pin": False})
        _fit_zoom(page)
        page.locator("#btn-trust-modal").click()
        page.wait_for_timeout(320)
        s4_bytes = page.screenshot()
        _close_modal_if_open(page)

        # Scene 5: Dr. Morales batch-shift critique refuted + bespoke lab-batch comparator widget in right dock!
        _sdk(page, "focusFigure", {"figureId": "h3_polar_multiring", "pin": False})
        _sdk(page, "setView", {"viewId": "__original__"})
        _sdk(page, "selectEntities", {"entities": ["A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cattle/KS/14/2024"]})
        _click_dock_tab(page, "artifacts")
        _fit_zoom(page)
        s5_bytes = page.screenshot()

        # Scene 6: Side-by-side v1 (24 isolates) + 2025 v2 (28 isolates, replayed view!) + bottom 5-fig topology drawer
        _sdk(page, "clearSelection", {})
        _sdk(page, "focusFigure", {"figureId": "h3_polar_multiring", "pin": False})
        _sdk(page, "setView", {"viewId": "natcomm_single_cb"})
        _sdk(page, "focusFigure", {"figureId": "h5_polar_multiring_v2", "pin": True})
        # Activate replayed view on v2 as well
        page.evaluate(
            """() => {
              window.postMessage({type:'gloss-sdk-cmd', cmd:'focusFigure', payload:{figureId:'h5_polar_multiring_v2', pin:false}}, '*');
            }"""
        )
        page.wait_for_timeout(200)
        _sdk(page, "setView", {"viewId": "natcomm_single_cb_v2"})
        _sdk(page, "focusFigure", {"figureId": "h3_polar_multiring", "pin": True})
        _set_drawer(page, True)
        _fit_zoom(page)
        s6_bytes = page.screenshot()
        ctx.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    scenes = [
        (
            "scene01_group_meeting_locate.png",
            s1_bytes,
            {
                "step_badge": "第一幕 1 / 6",
                "top_title": "组会激光笔突袭：三秒在斜体进化树上锁定耐药人源株并摊开底层真值",
                "status_pill": "StatTree 行血缘直连 · Plotmath 斜体配准 24/24",
                "left_subtitle": "林澈 ↔ AI 科研搭档",
                "url_label": "127.0.0.1 · h1_h5n1_rect_tree.gloss",
                "right_caption": "右窗实景：主图高亮 A/human/TX/18/2024，右栏「检视」直接摊开 IC50 = 14.8 nM、PB2-E627K 与内嵌 R 源码",
                "messages": [
                    {
                        "role": "user",
                        "author": "林澈 (病原基因组博三)",
                        "time": "周五 09:42",
                        "text": "导师正在组会上指着屏幕问：德州牧场工人那株 A/human/TX/18/2024 在哪一支？奥司他韦 IC50 多少、比野鸟基线高几倍？快在右窗帮我点亮它！",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt focus locate h1_h5n1_rect_tree.gloss --entities A/human/TX/18/2024",
                            "glt query h1_h5n1_rect_tree.gloss --kind table --table raw",
                            "glt view compile h1_h5n1_rect_tree.gloss --id meeting_spotlight_tx18",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "周五 09:42",
                        "text": "已在右窗精准点亮 A/human/TX/18/2024（树节点 #18）：\n1) 奥司他韦 IC50 = 14.8 nM，是 16 株野鸟中位数 (0.72 nM) 的 20.6 倍；\n2) 紧邻美国奶牛分支，同时携带哺乳动物适应突变 PB2-E627K 与耐药位点 NA-H275Y。",
                    },
                    {
                        "role": "note",
                        "title": "我的组会现场体会",
                        "text": "不用当众切回 RStudio 翻 CSV 了——哪怕开了 parse=TRUE 斜体，点一下毒株就能直接对着底层真值表答上导师追问。",
                    },
                ],
            },
        ),
        (
            "scene02_aplot_region_pin.png",
            s2_bytes,
            {
                "step_badge": "第二幕 2 / 6",
                "top_title": "树与表型三联拼图（aplot）：在耐药柱上拖框插图钉 #1，自动穿透回左侧进化支",
                "status_pill": "复合容器自动分治 · 写入 .gloss.work/comments.json (#1)",
                "left_subtitle": "林澈 ↔ AI 科研搭档",
                "url_label": "127.0.0.1 · h2_tree_ic50_aplot.gloss",
                "right_caption": "右窗实景：aplot 三面板完整解包，耐药柱顶部虚线选框与图钉 #1 已翻绿 ✓，右栏给出跨面板基因型共性",
                "messages": [
                    {
                        "role": "user",
                        "author": "林澈 (病原基因组博三)",
                        "time": "周五 15:18",
                        "text": "我把进化树、IC50 柱状图和突变热图用 aplot 拼成三联图了，刚在中间超过 10 nM 的三根长柱子上拖框插了图钉 #1，帮我看看它们在左图聚在一起吗？",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt comment list h2_tree_ic50_aplot.gloss --status open",
                            "glt focus decode h2_tree_ic50_aplot.gloss --box 355,38,495,128",
                            "glt comment reply h2_tree_ic50_aplot.gloss --id C1 --resolve",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "周五 15:19",
                        "text": "图钉 #1 已核查翻绿！框中三株为 A/human/TX/18/2024 (14.8)、A/cattle/TX/12/2024 (12.9) 与 A/cattle/KS/14/2024 (11.4 nM)：\n• 左面板：全部聚于美国奶牛—人单系溢出支；\n• 右面板：3/3 共享 PB2-E627K，人源株额外叠加 NA-H275Y。",
                    },
                ],
            },
        ),
        (
            "scene03_ggnewscale_cb_safe.png",
            s3_bytes,
            {
                "step_badge": "第三 & 四幕 3 / 6",
                "top_title": "多环 ggnewscale 改顶刊色盲单栏版：三套色阶与图例原子同步，外圈常量蓝柱零误伤",
                "status_pill": "Fidelity Gate PASS · 图例双射守恒 · Δ = 0.000 pt",
                "left_subtitle": "林澈 ↔ AI 科研搭档",
                "url_label": "127.0.0.1 · h3_polar_multiring.gloss (natcomm_single_cb)",
                "right_caption": "右窗实景：激活色盲安全单栏视图，宿主/PB2/IC50 三套色阶与图例同步更新，外圈 #3B82F6 常量测序深度柱纹丝未变",
                "messages": [
                    {
                        "role": "user",
                        "author": "林澈 (病原基因组博三)",
                        "time": "周六 22:40",
                        "text": "师兄上次用普通脚本硬改多环树 SVG 颜色，结果图例没跟着变、连外圈常量蓝柱都被染花了！帮我安全编译一版色盲友好单栏视图，千万锁死比例尺和外圈蓝柱。",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt view verify h3_polar_multiring.gloss tmp_bad.svg -> FAIL (guide_desync)",
                            "glt view compile h3_polar_multiring.gloss --profile colorblind-safe",
                            "glt view verify -> PASS (max_affine_residual_pt = 0.000)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "周六 22:41",
                        "text": "已按多色阶通道族令牌编译 natcomm_single_cb 并通过数学保真门禁：\n• 宿主点与 PB2 环自动错位轮转 Okabe-Ito 色板，IC50 环与连续色带同步切为 Cividis；\n• 外圈 24 根无标度常量蓝柱 (#3B82F6) 零触碰，极坐标标签沿射线径向避让。",
                    },
                ],
            },
        ),
        (
            "scene04_viewclade_clip_alert.png",
            s4_bytes,
            {
                "step_badge": "第五幕 4 / 6",
                "top_title": "viewClade 局部放大藏掉一半野鸟株：顶栏黄灯高声预警，避免投稿漏写图注",
                "status_pill": "Gate B 视口裁切披露 · VIEWPORT_CLIP_WARNING",
                "left_subtitle": "林澈 ↔ AI 科研搭档",
                "url_label": "127.0.0.1 · h4_viewclade_mammal.gloss",
                "right_caption": "右窗实景：顶栏自动亮起黄色「丢行提示」，点开盾牌清楚列出 12/24 株野鸟落在 viewClade 视口框外",
                "messages": [
                    {
                        "role": "user",
                        "author": "林澈 (病原基因组博三)",
                        "time": "周日 14:10",
                        "text": "我用 viewClade() 把北美哺乳动物分支局部放大做成了 Fig 4，右窗顶栏怎么立刻亮起黄色提示了？顺便帮我对一下正文写的 n = 24 会不会被内部节点干扰。",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt audit h4_viewclade_mammal.gloss -> WARN (VIEWPORT_CLIP_WARNING)",
                            "glt audit h1_h5n1_rect_tree.gloss --claim 'nrow(raw)==24' -> VERIFIED",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "周日 14:11",
                        "text": "这正是内生诚信护栏在帮咱们排雷：\n1) Fig 4 被 viewClade 裁出了 12/24 株欧亚野鸟，必须在图注写明「局部放大展示 12/24 株」；\n2) 全树样本量核对已自动按 isTip==TRUE 隔离 23 个内部节点，n = 24 核验通过！",
                    },
                ],
            },
        ),
        (
            "scene05_morales_batch_refute.png",
            s5_bytes,
            {
                "step_badge": "第六幕 5 / 6",
                "top_title": "跨洋合作者质疑「德州实验室批次假象」：回炉三中心原表当场证伪并挂载核验微件",
                "status_pill": "WHO 斜杠毒株名保护 · HYP-LAB-BATCH: REFUTES",
                "left_subtitle": "林澈 & Dr. Morales ↔ AI 搭档",
                "url_label": "127.0.0.1 · h3_polar_multiring.gloss (微件栏)",
                "right_caption": "右窗实景：图钉 #1 已翻绿 ✓，右栏微件直观对照三家实验室哺乳动物支系与同批野鸟 IC50，证伪批次偏移",
                "messages": [
                    {
                        "role": "user",
                        "author": "林澈 (病原基因组博三)",
                        "time": "周一 10:05",
                        "text": "美国合作者 Dr. Morales 点开离线画布后插了图钉 #1，问高 IC50 会不会只是德州实验室 TX_VetLab_B3 单批次检测偏高？帮我回炉查清并挂个对照卡片回复她。",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt work add-hypothesis --id HYP-LAB-BATCH -> verdict: REFUTES",
                            "glt work add-hypothesis --id HYP-PB2-MAMMAL-CLADE -> verdict: SUPPORTS",
                            "glt artifact put h3_polar_multiring.gloss --id mammal-clade-ic50-comparator",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "周一 10:06",
                        "text": "批次假说已被硬数据正式证伪 (REFUTES) 并记入账本：\n• 8 株哺乳动物支系横跨德州、USDA Ames 与欧洲三家独立参考实验室；\n• 德州同批次测定的 4 株野鸟对照 IC50 仅为 0.74~0.84 nM。核验微件已挂载至右栏！",
                    },
                ],
            },
        ),
        (
            "scene06_v2_mrca_replay_living.png",
            s6_bytes,
            {
                "step_badge": "第七幕 6 / 6",
                "top_title": "2025 补入 4 株加州新毒株整数节点全漂移：凭 MRCA 支系锁一键重放并打包离线活图",
                "status_pill": "MRCA 抗漂移重放 PASS · 导出 6.33 MB .gloss.html",
                "left_subtitle": "林澈 ↔ AI 科研搭档",
                "url_label": "127.0.0.1 · v1 (24株) ∥ v2 (28株) 同台对照",
                "right_caption": "右窗实景：v1 与 2025 扩充版 v2 并排钉上舞台，全套色盲排版与支系聚光灯无损复现，底部展开 5 图全域拓扑抽屉",
                "messages": [
                    {
                        "role": "user",
                        "author": "林澈 (病原基因组博三)",
                        "time": "返修前夕 19:30",
                        "text": "哨点刚补来 4 株 2025 加州奶牛与人源新株，重跑建树后节点号全变了！帮我把 v1 调好的单栏色盲规格一键重放到 28 株新树 v2 上，并导出离线活图随稿提交。",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt view replay natcomm_single_cb/spec.json --on h5_polar_multiring_v2.gloss",
                            "glt graph read showcase/output_h5n1_story --tree",
                            "glt export-living h3_polar_multiring.gloss --project-dir output_h5n1_story",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "返修前夕 19:31",
                        "text": "跨年重放一次性 PASS（Δ = 0.000 pt）！\n• 依托 MRCA 拓扑锚点自动在新树锁定扩展后的 12 株哺乳动物支系；\n• 已打包单文件离线交互活图 (6.33 MB)，审稿人免装 R 双击即可复核全链路数据与代码。",
                    },
                ],
            },
        ),
    ]

    for fname, png_b, spec in scenes:
        _render_html_to_png(browser, _compose_dual_window_html(spec, png_b), ASSETS_H5N1 / fname, 1640, 920)


def capture_hcc_story(browser: Browser) -> None:
    ASSETS_HCC.mkdir(parents=True, exist_ok=True)
    _render_html_to_png(
        browser,
        _paradigm_html(
            "十四天 *Cancer Cell* 大修：从「8 套绘图包各自手修」到「Gloss 跨组学活证据网」",
            "林博士的 48→56 例肝癌抗 PD-1 免疫耐药队列：不碰 Illustrator，如何零失真回应 4 位审稿人？",
            "传统大修噩梦：多组学异构图表的四重断链",
            [
                "oncoPrint / 热图 / KM 生存图手改色盲配色，极易漏改突变块或放大删失 '+'",
                "240 基因热图开了 use_raster=TRUE 变成单张位图，根本标不出异常患者 HCC_P19",
                "ggbreak 断轴与 ylim 悄悄吞掉极值样本，survminer 47 时间行与 48 人对不上账",
                "第 12 天临床补来 8 例新验证患者，先前 18 张图精调排版全部推倒重来",
            ],
            "AI + Gloss 修回新范式：左窗指挥 Agent 排雷破案 ⇄ 右窗 Gloss 跨图锁真值",
            [
                ("① 跨 8 大 R 包零失真改版", "132+ 突变块与图例原子换色，仿射拟合排除文字，死保 KM 删失 '+' 符号"),
                ("② 光栅位图与弦图解析寻址", "凭 ir.orders 在单张光栅热图与 circlize 弦图上精准点亮 HCC_P19 与 SPP1"),
                ("③ 审稿级四门控诚信排雷", "顶栏黄灯 + OOB X-Ray 抓出越界丢点，生存汇总表自动核准 cohort_n = 48"),
                ("④ 18 图证据网与 v2 秒级重放", "证伪 FFPE 批次假说，56 例扩充集一键重放，打包离线 .gloss.html 交审稿人"),
            ],
            "事实层固若金汤 (Δ = 0.000 pt) · 认识论正反分支全留痕",
        ),
        ASSETS_HCC / "fig00_hcc_paradigm.png",
        1400,
        470,
    )

    proc, url = _start_gloss_server(ROOT / "showcase" / "output_hcc_story")
    try:
        ctx = browser.new_context(viewport={"width": 1120, "height": 760}, device_scale_factor=2)
        page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(600)

        # Scene 1: Reviewer #1 OncoPrint double-column colorblind-safe view + HCC_P19 inspected
        _close_modal_if_open(page)
        _set_drawer(page, False)
        _sdk(page, "focusFigure", {"figureId": "c1_oncoprint_landscape", "pin": False})
        _sdk(page, "setView", {"viewId": "cc_double_cb"})
        _sdk(page, "selectEntities", {"entities": ["HCC_P19"]})
        _click_dock_tab(page, "inspect")
        _fit_zoom(page)
        s1_bytes = page.screenshot()

        # Scene 2: Reviewer #2 240-gene rasterized heatmap analytical spotlight on HCC_P19 + SPP1 + CXCL9
        _sdk(page, "clearSelection", {})
        _sdk(page, "focusFigure", {"figureId": "c2_bulk240_raster_heatmap", "pin": False})
        _sdk(page, "setView", {"viewId": "reviewer2_spotlight"})
        _sdk(page, "selectEntities", {"entities": ["HCC_P19", "SPP1", "CXCL9"]})
        _click_dock_tab(page, "inspect")
        _fit_zoom(page)
        s2_bytes = page.screenshot()

        # Scene 3: Reviewer #3 Audit — ggbreak yellow topbar drop alert + Trust modal open alongside KM survival
        _sdk(page, "clearSelection", {})
        _sdk(page, "focusFigure", {"figureId": "c3_afp_ggbreak", "pin": False})
        _sdk(page, "focusFigure", {"figureId": "c6_km_survival", "pin": True})
        _fit_zoom(page)
        page.locator("#btn-trust-modal").click()
        page.wait_for_timeout(320)
        s3_bytes = page.screenshot()
        _close_modal_if_open(page)

        # Scene 4: Wet-lab collaborator pheatmap + vertically stacked T_cell %v% Myeloid + Chen's Pin #1 resolved
        _sdk(page, "focusFigure", {"figureId": "c4_tcell_myeloid_vert", "pin": False})
        _sdk(page, "focusFigure", {"figureId": "c4b_chen_pheatmap", "pin": True})
        _click_dock_tab(page, "comments")
        _fit_zoom(page)
        s4_bytes = page.screenshot()

        # Scene 5: Cross-figure resistance evidence network — circlize chord diagram + HCC_P19 7-fig dock lens + bottom drawer
        _sdk(page, "focusFigure", {"figureId": "c5_cellchat_chord", "pin": False})
        _click_dock_tab(page, "artifacts")
        _set_drawer(page, True)
        _fit_zoom(page)
        s5_bytes = page.screenshot()

        # Scene 6: Reviewer #4 Day-12 +8 validation patients (n=56) replayed view + Export Living Unit modal
        _sdk(page, "focusFigure", {"figureId": "c2_bulk240_raster_heatmap_v2", "pin": False})
        _sdk(page, "setView", {"viewId": "reviewer2_spotlight_v2"})
        _fit_zoom(page)
        page.locator("#btn-export-open").click()
        page.wait_for_timeout(320)
        s6_bytes = page.screenshot()
        _close_modal_if_open(page)
        ctx.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    scenes = [
        (
            "scene01_oncoprint_double_cb.png",
            s1_bytes,
            {
                "step_badge": "修回一 1 / 6",
                "top_title": "回应审稿人 #1：OncoPrint 全图转双栏色盲友好，突变块与图例 100% 原子联动",
                "status_pill": "orphaned_guide_recolor = 0 · Δ = 0.000 pt",
                "left_subtitle": "林博士 ↔ AI 修回搭档",
                "url_label": "127.0.0.1 · c1_oncoprint_landscape.gloss (cc_double_cb)",
                "right_caption": "右窗实景：OncoPrint 全部复合突变块与图例同步切换色盲安全色，选中 HCC_P19 确认 B2M/JAK1 完好无缺失",
                "messages": [
                    {
                        "role": "user",
                        "author": "林博士 (肿瘤计算博四)",
                        "time": "Day 1 · 09:15",
                        "text": "审稿人 #1 要求全套 18 张跨包图表统一改 Cancer Cell 双栏 + 色盲友好。先拿最复杂的 OncoPrint 瀑布图开刀，千万别出现图例变色而中间突变块没动的乌龙！",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt view compile c1_oncoprint_landscape.gloss --profile nature-double",
                            "glt view verify -> PASS (mutation marks + top TMB bar + legend synced)",
                            "glt focus locate c1_oncoprint_landscape.gloss --entities HCC_P19",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "Day 1 · 09:16",
                        "text": "cc_double_cb 已编译通过保真门禁（仿射残差 0.000 pt）！\n• 全部 Missense / Truncating / Splice 突变块与图例色块原子同步更新；\n• 同时核实高 TMB 耐药患者 HCC_P19 (14.6 mut/Mb) 的 B2M 与 JAK1 均完好，排除抗原呈递缺失耐药。",
                    },
                ],
            },
        ),
        (
            "scene02_raster240_spotlight.png",
            s2_bytes,
            {
                "step_badge": "修回二 2 / 6",
                "top_title": "回应审稿人 #2：哪怕是 240 基因光栅位图热图，也能解析反算坐标精准点亮 HCC_P19",
                "status_pill": "use_raster=TRUE 解析坐标寻址 · reviewer2_spotlight PASS",
                "left_subtitle": "林博士 ↔ AI 修回搭档",
                "url_label": "127.0.0.1 · c2_bulk240_raster_heatmap.gloss",
                "right_caption": "右窗实景：在单张 PNG 光栅热图上解析锁定第 19 列 HCC_P19 与 SPP1 (+3.42) / CXCL9 (-1.86) 极性翻转位点",
                "messages": [
                    {
                        "role": "user",
                        "author": "林博士 (肿瘤计算博四)",
                        "time": "Day 3 · 14:30",
                        "text": "审稿人 #2 抱怨在 240 基因大图里根本找不到异常患者 HCC_P19 和 SPP1/CXCL9——可这张热图开了 use_raster=TRUE 压成了一张位图，你还能准确定位吗？",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt focus locate c2_bulk240_raster_heatmap.gloss --entities HCC_P19,SPP1,CXCL9",
                            "glt view compile c2_bulk240_raster_heatmap.gloss --id reviewer2_spotlight",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "Day 3 · 14:31",
                        "text": "已通过 ir.orders 行列聚类序与面板物理框解析反算出精确网格坐标并点亮：\n• HCC_P19 处 SPP1 高达 +3.42 SD，而效应趋化因子 CXCL9 跌至 -1.86 SD；\n• 极端极性翻转在位图热图上一眼可辨！",
                    },
                ],
            },
        ),
        (
            "scene03_ggbreak_km_audit.png",
            s3_bytes,
            {
                "step_badge": "修回三 3 / 6",
                "top_title": "回应审稿人 #3：顶栏黄灯揪出断轴越界丢点，生存曲线自动核准 cohort_n = 48",
                "status_pill": "SILENT_OOB_DROP 捕获 · KM cohort_n = 48 VERIFIED",
                "left_subtitle": "林博士 ↔ AI 修回搭档",
                "url_label": "127.0.0.1 · c3_afp_ggbreak ∥ c6_km_survival",
                "right_caption": "右窗实景：左图顶栏黄灯当场抓出 ylim 硬截断漏掉的极值患者，右图 KM 生存曲线核准 48 人且死保删失 '+' 号",
                "messages": [
                    {
                        "role": "user",
                        "author": "林博士 (肿瘤计算博四)",
                        "time": "Day 5 · 21:05",
                        "text": "统计审稿人 #3 追问为什么 KM 生存底表有 47 行却写 48 例患者，还问 AFP 断轴图有没有漏画样本。帮我跑一轮最严的四门控审计！",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt audit c6_km_survival.gloss --claim 'nrow(raw)==48' -> VERIFIED (cohort_n=48)",
                            "glt audit c3_afp_ggbreak.gloss -> WARN (SILENT_OOB_DROP: AFP=710 > ylim 650)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "Day 5 · 21:06",
                        "text": "一证清白、一抓真雷：\n1) KM 生存图识别出 survival_curve_summary，t=0 初始风险人数 22+26=48 人 VERIFIED，删失 '+' 零缩放变形；\n2) AFP 断轴图因写死 ylim(0,650) 悄悄吞掉了 HCC_P44 (710 ng/mL)！放宽上限即可彻底清零。",
                    },
                ],
            },
        ),
        (
            "scene04_dual_heatmap_pheatmap.png",
            s4_bytes,
            {
                "step_badge": "修回四 4 / 6",
                "top_title": "不重写湿实验师姐一行 pheatmap 代码：双热图精准点选路由，图钉 #1 追查蜡块批次",
                "status_pill": "原生解构 pheatmap · 多矩阵点击零串表",
                "left_subtitle": "林博士 & 陈师姐 ↔ AI 搭档",
                "url_label": "127.0.0.1 · T_cell %v% Myeloid ∥ 陈师姐 pheatmap",
                "right_caption": "右窗实景：垂直堆叠双热图与合作者 pheatmap 同台联动，右栏陈师姐图钉 #1 已翻绿 ✓ 并排除 Batch_2 降解疑虑",
                "messages": [
                    {
                        "role": "user",
                        "author": "林博士 (肿瘤计算博四)",
                        "time": "Day 7 · 16:20",
                        "text": "陈师姐只会用 pheatmap 不让我改她代码，刚在双热图 HCC_P19 上插了图钉 #1，怀疑是不是 Batch_2 那批蜡块 RNA 降解导致 CXCL9 假阴性？",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt comment list c4_tcell_myeloid_vert.gloss --status open",
                            "glt work add-hypothesis --id HYP-FFPE-BATCH-RIN -> verdict: REFUTES",
                            "glt comment reply c4_tcell_myeloid_vert.gloss --id C1 --resolve",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "Day 7 · 16:21",
                        "text": "陈师姐的 pheatmap 已原样接管并完成色盲同步！图钉 #1 回炉病理质控台账已证伪 (REFUTES)：\n• HCC_P19 的 RIN = 7.8（高于全队列中位数 7.6）；\n• 同属 Batch_2 的同行患者多数获得临床缓解且 CXCL9 正常高表达。",
                    },
                ],
            },
        ),
        (
            "scene05_evidence_graph_lens.png",
            s5_bytes,
            {
                "step_badge": "修回五 5 / 6",
                "top_title": "跨组学证据网合拢：circlize 弦图 + HCC_P19 跨 7 图证据穿透微件 + 全域语义图谱",
                "status_pill": "REFUTES / SUPPORTS / UNMEASURED 三态留痕",
                "left_subtitle": "林博士 ↔ AI 修回搭档",
                "url_label": "127.0.0.1 · c5_cellchat_chord.gloss + 跨图穿透微件",
                "right_caption": "右窗实景：主舞台展示 Macro_SPP1→CD8_Tex 排斥弦图，右栏挂载 HCC_P19 跨组学穿透卡，底部展开全域语义证据网",
                "messages": [
                    {
                        "role": "user",
                        "author": "林博士 (肿瘤计算博四)",
                        "time": "Day 9 · 20:10",
                        "text": "把整套图的跨角色实体连成证据网，再帮我在右栏挂一块『HCC_P19 跨图证据穿透卡』，把证实的极性机制、证伪的批次假说和未测的空间距离都摆清楚。",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt graph read showcase/output_hcc_story --node-id HCC_P19",
                            "glt artifact put showcase/output_hcc_story --id hcc-p19-cross-figure-lens",
                            "glt work decide --target HYP-SPP1-CXCL9-AXIS --disposition accepted",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "Day 9 · 20:11",
                        "text": "跨图语义网已就绪（自动剥离 response= 前缀并归一跨包实体角色）：\n• SUPPORTS：Macro_SPP1 扩增 (34.2%) 驱动 SPP1↑/CXCL9↓ 免疫排斥；\n• UNMEASURED：20 μm 空间物理接触距离诚实标为未测边界写入 Discussion。",
                    },
                ],
            },
        ),
        (
            "scene06_v2_56patients_living.png",
            s6_bytes,
            {
                "step_badge": "修回六 6 / 6",
                "top_title": "回应审稿人 #4：第 12 天补入 8 例新患者 (48→56 例) 秒级无损重放，打包离线活图交审",
                "status_pill": "v1→v2 重放 PASS (Δ=0.0pt) · 单文件离线 .gloss.html",
                "left_subtitle": "林博士 ↔ AI 修回搭档",
                "url_label": "127.0.0.1 · c2_bulk240_raster_heatmap_v2.gloss (n=56)",
                "right_caption": "右窗实景：56 例扩充队列光栅热图自动重锚定聚光灯，弹出导出面板一键打包单文件离线 .gloss.html 随修回信提交",
                "messages": [
                    {
                        "role": "user",
                        "author": "林博士 (肿瘤计算博四)",
                        "time": "Day 12 · 23:15",
                        "text": "临床刚追回 8 例新验证患者 (总计 56 例)，后天就截止提交！快把 v1 调好的双栏色盲和聚光灯规范一键重放到 v2 上，再打成一个离线 .gloss.html 附给四位审稿人！",
                    },
                    {
                        "role": "tools",
                        "calls": [
                            "glt view replay reviewer2_spotlight/spec.json --on c2_bulk240_raster_heatmap_v2.gloss",
                            "glt export-living c4_tcell_myeloid_vert.gloss --project-dir output_hcc_story",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "Day 12 · 23:16",
                        "text": "56 例扩充集重放一次性 PASS（新增耐药病例 HCC_V06 完美复现 SPP1 +2.98 / CXCL9 -1.52）！\n已生成自包含离线活图修回包，四位审稿人无需安装 R 或联网，双击浏览器即可点查任意患者真值与证伪账本。",
                    },
                ],
            },
        ),
    ]

    for fname, png_b, spec in scenes:
        _render_html_to_png(browser, _compose_dual_window_html(spec, png_b), ASSETS_HCC / fname, 1640, 920)


def main() -> None:
    with sync_playwright() as pw:
        launch_kwargs: dict[str, Any] = {"headless": True}
        if Path(CHROME_EXEC).exists():
            launch_kwargs["executable_path"] = CHROME_EXEC
        browser = pw.chromium.launch(**launch_kwargs)
        try:
            capture_h5n1_story(browser)
            capture_hcc_story(browser)
        finally:
            browser.close()
    print("Rendered 14 HiDPI figures cleanly!")


if __name__ == "__main__":
    main()
