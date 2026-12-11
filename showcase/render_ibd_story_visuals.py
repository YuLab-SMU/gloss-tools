#!/usr/bin/env python3
"""Render 11 crisp 2x HiDPI dual-window split-workbench visuals for the latest-code Gloss story.

Layout design:
  - Left pane (420px): Authentic AI Workbench Chat UI (Human natural-language prompt -> Agent
    Gloss MCP tool calls -> gated reply & verification note), or WeChat offline file transfer
    panel for Prof. Xu's zero-AI high-speed-train scene (Fig 10).
  - Right pane (1440px): 100% UNCRAMPED live Chromium capture from the latest built
    `packages/canvas/index.html` and real R-compiled `showcase/output_ibd_story/` object space.
  - Total width = 1900px @ 2x HiDPI (3800px), so BOTH the Human-Agent chat AND the full 4-surface
    latest Gloss UI remain ultra-sharp and completely legible on A4 paper.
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
IBD_DIR = ROOT / "showcase" / "output_ibd_story"
ASSETS_DIR = ROOT / "docs" / "stories" / "assets" / "ibd"
CHROME_EXEC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

sys.path.insert(0, str(ROOT / "packages" / "engine" / "src"))
from gloss_tools import import_comments, reply_comment  # noqa: E402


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
    meta = json.loads(line)
    return proc, str(meta["url"])


def _sdk(page: Page, cmd: str, payload: dict[str, Any] | None = None, wait_ms: int = 450) -> None:
    page.evaluate(
        "([c, p]) => window.postMessage({type: 'gloss-sdk-cmd', cmd: c, payload: p || {}}, '*')",
        [cmd, payload or {}],
    )
    page.wait_for_timeout(wait_ms)


def _frame_dual_workbench(
    browser: Browser,
    raw_png: bytes,
    out_path: Path,
    *,
    badge: str,
    title: str,
    status: str,
    right_title: str,
    right_sub: str,
    messages: list[dict[str, Any]],
    accent: str = "#0f766e",
    left_badge: str = "视窗 A · AI 工作台（人 ⇄ Agent）",
    left_sub: str = "自然语言指挥 · Gloss MCP",
    input_hint: str = "自然语言指挥 Agent 查数、建图、改版或核验…",
    offline_mode: bool = False,
    raw_w: int = 1440,
    raw_h: int = 900,
) -> None:
    """Compose a true 1900px split-workbench frame: Left AI Chat (420px) + Right Full 1440px Live Gloss UI."""
    b64 = base64.b64encode(raw_png).decode("ascii")
    e = html.escape
    pad = 14
    gap = 12
    hdr_h = 48
    pane_hdr_h = 40
    left_w = 420
    right_w = raw_w
    body_h = raw_h + pane_hdr_h + 2
    total_w = left_w + right_w + gap + pad * 2
    total_h = hdr_h + body_h + pad * 2 + 10

    msgs_html: list[str] = []
    for m in messages:
        role = m["role"]
        if role == "user":
            msgs_html.append(
                f"""
                <div class="bubble user-b">
                  <div class="b-hdr">
                    <span class="avatar u-av">{e(m.get('badge', '人'))}</span>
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
                  <div class="t-hdr">{e(m.get('header', 'GLOSS MCP TOOL CALLS'))}</div>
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
                    <span class="b-name">{e(m.get('author', 'AI 科研助手 · Gloss MCP'))}</span>
                    <span class="b-time">{e(m.get('time', ''))}</span>
                  </div>
                  <div class="b-txt">{body_lines}</div>
                </div>
                """
            )
        elif role == "file":
            msgs_html.append(
                f"""
                <div class="bubble file-b">
                  <div class="f-row">
                    <span class="f-ico">{e(m.get('icon', '📄'))}</span>
                    <div class="f-meta">
                      <div class="f-name">{e(m['filename'])}</div>
                      <div class="f-sub">{e(m['meta'])}</div>
                    </div>
                  </div>
                </div>
                """
            )
        elif role == "note":
            msgs_html.append(
                f"""
                <div class="bubble note-b">
                  <div class="n-hdr">✦ {e(m.get('title', '人在右窗 Gloss 的操作'))}</div>
                  <div class="n-txt">{e(m['text'])}</div>
                </div>
                """
            )

    left_badge_bg = "#92400e" if offline_mode else "#1e3a8a"
    left_badge_fg = "#fef3c7" if offline_mode else "#bfdbfe"
    input_bar_html = (
        """
        <div class="offline-pill-bar">
          <span class="o-dot"></span>
          <span>高铁隧道断网中 · 无需 AI 聊天框 · 双击本地 .gloss.html 即可审图</span>
        </div>
        """
        if offline_mode
        else f"""
        <div class="chat-input-bar">
          <span>{e(input_hint)}</span>
          <span class="send-btn">发送 ↵</span>
        </div>
        """
    )

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: {pad}px; width: {total_w}px; height: {total_h}px;
    background: #0b1120;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", "Inter", sans-serif;
    color: #e2e8f0; display: flex; flex-direction: column; gap: 10px; overflow: hidden;
  }}
  .chrome {{
    height: {hdr_h}px; padding: 0 18px; border-radius: 12px;
    background: #162033; border: 1px solid #263449;
    display: flex; align-items: center; justify-content: space-between; gap: 14px;
  }}
  .c-left {{ display: flex; align-items: center; gap: 12px; min-width: 0; }}
  .dots {{ display: flex; gap: 6px; flex-shrink: 0; }}
  .dot {{ width: 10px; height: 10px; border-radius: 50%; }}
  .d-r {{ background: #ff5f57; }} .d-y {{ background: #febc2e; }} .d-g {{ background: #28c840; }}
  .pill {{
    background: {accent}; color: #f8fafc; font-weight: 700; font-size: 12.5px;
    padding: 4px 12px; border-radius: 999px; white-space: nowrap; flex-shrink: 0;
  }}
  .title {{
    font-size: 15px; font-weight: 700; color: #f8fafc;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .status {{
    border: 1px solid rgba(52, 211, 153, 0.38); background: rgba(16, 185, 129, 0.12);
    color: #6ee7b7; font-size: 12px; font-weight: 600; padding: 4px 13px; border-radius: 999px;
    white-space: nowrap; flex-shrink: 0; display: flex; align-items: center; gap: 7px;
  }}
  .s-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #10b981; }}

  .workspace {{
    flex: 1; display: grid; grid-template-columns: {left_w}px {right_w}px; gap: {gap}px; min-height: 0;
  }}
  .pane-left {{
    background: #111827; border: 1px solid #263449; border-radius: 12px;
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .pane-hdr {{
    height: {pane_hdr_h}px; padding: 0 13px; display: flex; align-items: center; justify-content: space-between;
    background: #141e30; border-bottom: 1px solid #233046; flex-shrink: 0; gap: 8px;
  }}
  .ph-badge-a {{
    background: {left_badge_bg}; color: {left_badge_fg}; font-size: 11.4px; font-weight: 700;
    padding: 3px 9px; border-radius: 999px; white-space: nowrap;
  }}
  .ph-sub {{
    font-size: 11px; color: #94a3b8; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }}
  .chat-scroll {{
    flex: 1; padding: 13px; display: flex; flex-direction: column; gap: 11px; overflow: hidden;
  }}
  .bubble {{ border-radius: 11px; padding: 11px 13px; font-size: 13.2px; line-height: 1.56; }}
  .user-b {{ background: #182640; border: 1px solid #2d446c; }}
  .ai-b {{ background: #121f30; border: 1px solid #22354f; }}
  .b-hdr {{ display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }}
  .avatar {{
    width: 23px; height: 23px; border-radius: 50%; font-size: 11px; font-weight: 800;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .u-av {{ background: #2563eb; color: #ffffff; }}
  .ai-av {{ background: #059669; color: #ffffff; }}
  .b-name {{ font-weight: 700; font-size: 12.6px; color: #f8fafc; }}
  .b-time {{ margin-left: auto; font-size: 11px; color: #64748b; font-family: ui-monospace, Menlo, monospace; }}
  .b-txt {{ color: #e2e8f0; }}

  .tool-b {{
    background: #0b1322; border: 1px solid #1e3a5f;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 10.8px; padding: 9px 11px;
  }}
  .t-hdr {{ color: #60a5fa; font-weight: 700; font-size: 10.6px; margin-bottom: 5px; letter-spacing: 0.35px; }}
  .t-line {{ color: #34d399; line-height: 1.54; word-break: normal; overflow-wrap: break-word; }}

  .file-b {{ background: #172033; border: 1px solid #334155; padding: 10px 12px; }}
  .f-row {{ display: flex; align-items: center; gap: 10px; }}
  .f-ico {{ font-size: 22px; flex-shrink: 0; }}
  .f-name {{ font-size: 12.2px; font-weight: 700; color: #f8fafc; font-family: ui-monospace, Menlo, monospace; word-break: break-all; }}
  .f-sub {{ font-size: 11.2px; color: #94a3b8; margin-top: 2px; }}

  .note-b {{
    background: rgba(16, 185, 129, 0.09); border: 1px solid rgba(16, 185, 129, 0.36);
    margin-top: auto;
  }}
  .n-hdr {{ color: #34d399; font-weight: 700; font-size: 12.2px; margin-bottom: 4px; }}
  .n-txt {{ color: #d1fae5; font-size: 12.6px; line-height: 1.52; }}

  .chat-input-bar {{
    height: 40px; margin: 0 12px 12px 12px; padding: 0 10px 0 13px; border-radius: 9px;
    background: #0d1320; border: 1px solid #243248; display: flex; align-items: center; justify-content: space-between;
    gap: 8px; color: #64748b; font-size: 11.8px; flex-shrink: 0;
  }}
  .send-btn {{
    background: #1d4ed8; color: #fff; font-size: 11.4px; font-weight: 600;
    padding: 4px 11px; border-radius: 6px; white-space: nowrap; flex-shrink: 0;
  }}
  .offline-pill-bar {{
    height: 40px; margin: 0 12px 12px 12px; padding: 0 12px; border-radius: 9px;
    background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.36);
    display: flex; align-items: center; gap: 8px; color: #fcd34d; font-size: 11.6px; font-weight: 600;
    flex-shrink: 0;
  }}
  .o-dot {{ width: 8px; height: 8px; border-radius: 50%; background: #f59e0b; flex-shrink: 0; }}

  .pane-right {{
    background: #ffffff; border: 1px solid #334155; border-radius: 12px;
    display: flex; flex-direction: column; overflow: hidden;
    box-shadow: 0 12px 32px rgba(2, 6, 23, 0.42);
  }}
  .pane-hdr-r {{
    height: {pane_hdr_h}px; padding: 0 15px; display: flex; align-items: center; justify-content: space-between;
    background: #f1f5f9; border-bottom: 1px solid #cbd5e1; flex-shrink: 0; gap: 10px;
  }}
  .ph-r-left {{ display: flex; align-items: center; gap: 8px; min-width: 0; }}
  .ph-badge-b {{
    background: #065f46; color: #d1fae5; font-size: 11.4px; font-weight: 700;
    padding: 3px 9px; border-radius: 999px; white-space: nowrap; flex-shrink: 0;
  }}
  .ph-r-title {{ font-size: 13px; font-weight: 700; color: #0f172a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .ph-r-sub {{ font-size: 11.2px; color: #475569; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; white-space: nowrap; flex-shrink: 0; }}
  .canvas-frame {{ width: {raw_w}px; height: {raw_h}px; background: #ffffff; overflow: hidden; }}
  .canvas-frame img {{ width: {raw_w}px; height: {raw_h}px; display: block; }}
</style>
</head>
<body>
  <div class="chrome">
    <div class="c-left">
      <div class="dots"><span class="dot d-r"></span><span class="dot d-y"></span><span class="dot d-g"></span></div>
      <span class="pill">{e(badge)}</span>
      <span class="title">{e(title)}</span>
    </div>
    <div class="status"><span class="s-dot"></span>{e(status)}</div>
  </div>
  <div class="workspace">
    <aside class="pane-left">
      <div class="pane-hdr">
        <span class="ph-badge-a">{e(left_badge)}</span>
        <span class="ph-sub">{e(left_sub)}</span>
      </div>
      <div class="chat-scroll">{''.join(msgs_html)}</div>
      {input_bar_html}
    </aside>
    <section class="pane-right">
      <div class="pane-hdr-r">
        <div class="ph-r-left">
          <span class="ph-badge-b">视窗 B · Gloss 实时画布</span>
          <span class="ph-r-title">{e(right_title)}</span>
        </div>
        <span class="ph-r-sub">{e(right_sub)}</span>
      </div>
      <div class="canvas-frame"><img src="data:image/png;base64,{b64}" alt="Live Gloss UI"/></div>
    </section>
  </div>
</body>
</html>"""
    ctx = browser.new_context(viewport={"width": total_w, "height": total_h}, device_scale_factor=2)
    p = ctx.new_page()
    p.set_content(doc, wait_until="load")
    p.wait_for_timeout(180)
    p.screenshot(path=str(out_path))
    ctx.close()


def _render_fig00_gloss_feature_roadmap(browser: Browser, out_path: Path) -> None:
    """Render Figure 1: Three-way Human <-> Agent <-> Gloss loop + 7-pillar capability roadmap."""
    doc = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 28px 32px; width: 1560px; height: 900px;
    background: linear-gradient(145deg, #f8fafc 0%, #eff6ff 48%, #f0fdfa 100%);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", sans-serif;
    color: #0f172a; display: flex; flex-direction: column; gap: 16px;
  }
  .hdr { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #cbd5e1; padding-bottom: 12px; }
  .h-t { font-size: 27px; font-weight: 800; color: #0f172a; letter-spacing: -0.2px; }
  .h-s { font-size: 13.8px; color: #475569; margin-top: 5px; }
  .h-tag { background: #1d4e89; color: #fff; font-size: 12.5px; font-weight: 700; padding: 7px 15px; border-radius: 999px; white-space: nowrap; }

  .core-strip {
    background: #ffffff; border: 1.5px solid #93c5fd; border-radius: 14px; padding: 13px 18px;
    display: grid; grid-template-columns: 1.35fr 1fr 1fr 1fr; gap: 14px; align-items: center;
    box-shadow: 0 4px 14px rgba(29,78,137,0.06);
  }
  .cs-main { border-right: 1.5px dashed #cbd5e1; padding-right: 14px; }
  .cs-k { font-size: 11px; font-weight: 800; color: #1d4e89; letter-spacing: 0.4px; margin-bottom: 3px; }
  .cs-v { font-size: 14.5px; font-weight: 800; color: #0f172a; margin-bottom: 4px; }
  .cs-d { font-size: 12px; color: #475569; line-height: 1.48; }
  .tier { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 9px 12px; }
  .tier code { font-family: ui-monospace, Menlo, monospace; font-size: 11.5px; font-weight: 700; color: #0f766e; }
  .tier p { margin: 4px 0 0 0; font-size: 11.5px; color: #334155; line-height: 1.42; }

  .sec-lbl { font-size: 14.5px; font-weight: 800; color: #1e293b; display: flex; align-items: center; gap: 8px; }
  .dot { width: 9px; height: 9px; border-radius: 3px; background: #0f766e; }

  .pillars { display: grid; grid-template-columns: repeat(7, 1fr); gap: 10px; flex: 1; }
  .p-card {
    background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 13px; padding: 12px 11px;
    display: flex; flex-direction: column; justify-content: space-between;
    box-shadow: 0 3px 10px rgba(15,23,42,0.04);
  }
  .p-card.accent { border-color: #2563eb; background: linear-gradient(180deg, #eff6ff 0%, #ffffff 55%); }
  .p-card.teal { border-color: #0d9488; background: linear-gradient(180deg, #f0fdfa 0%, #ffffff 55%); }
  .p-num { font-size: 11px; font-weight: 800; color: #1d4e89; margin-bottom: 4px; }
  .p-card.teal .p-num { color: #0f766e; }
  .p-title { font-size: 13.8px; font-weight: 800; color: #0f172a; line-height: 1.32; margin-bottom: 7px; }
  .p-pain {
    font-size: 11px; color: #9a3412; background: #fff7ed; border: 1px solid #fed7aa;
    border-radius: 7px; padding: 5px 7px; line-height: 1.4; margin-bottom: 7px;
  }
  .p-feat { font-size: 11.6px; color: #334155; line-height: 1.5; flex: 1; }
  .p-foot {
    margin-top: 8px; padding-top: 7px; border-top: 1px dashed #cbd5e1;
    font-size: 10.8px; font-weight: 700; color: #047857; font-family: ui-monospace, Menlo, monospace;
  }

  .surf-bar {
    background: #0f172a; color: #e2e8f0; border-radius: 14px; padding: 14px 20px;
    display: grid; grid-template-columns: 1.15fr repeat(4, 1fr); gap: 12px; align-items: center;
  }
  .sb-hdr { font-size: 13.5px; font-weight: 800; color: #f8fafc; line-height: 1.45; }
  .sb-sub { font-size: 11.2px; color: #94a3b8; font-weight: 500; margin-top: 3px; }
  .s-box { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 9px 11px; }
  .s-box strong { display: block; font-size: 12.5px; color: #38bdf8; margin-bottom: 3px; }
  .s-box.ok strong { color: #34d399; }
  .s-box.purp strong { color: #c4b5fd; }
  .s-box.amb strong { color: #fbbf24; }
  .s-box span { font-size: 11px; color: #cbd5e1; line-height: 1.42; display: block; }
</style>
</head>
<body>
  <div class="hdr">
    <div>
      <div class="h-t">人指挥 Agent，Gloss 守底线：七大核心功能主线全景图</div>
      <div class="h-s">同一真实多组学课题（UC 抗 TNF 原发无应答 · 36→46 例 · 7 颗 R 晶核 · 核心异常病例 UC_019），左窗自然语言指挥 AI Agent、右窗 Gloss 实时验真与交付</div>
    </div>
    <div class="h-tag">人 ⇄ AI Agent ⇄ Gloss（2026 最新版）</div>
  </div>

  <div class="core-strip">
    <div class="cs-main">
      <div class="cs-k">双视窗三元协同定位（WHERE GLOSS SITS）</div>
      <div class="cs-v">左窗人机对话下指令，右窗 Gloss 承接事实与交互</div>
      <div class="cs-d">不取代主流 AI 工作台聊天框，而是补齐 AI 缺乏的视觉-空间硬事实操作台，让每一次生成都可验真、可精修、可离线审批。</div>
    </div>
    <div class="tier"><code>视窗 A · AI 对话窗</code><p>沈禾 / 陈屿自然语言下指令，AI Agent 自动调用 Gloss MCP / Skills 执行并回报门禁结果。</p></div>
    <div class="tier"><code>视窗 B · Gloss 实时画布</code><p>热同步呈现最新四态界面：点图查数、树枝直点、卷帘对比、零鬼影精修与关系图排雷。</p></div>
    <div class="tier"><code>离线出口 · .gloss.html</code><p>许教授高铁断网双击 1.12 MB 网页纯离线审图，回传 1.6 KB 回执再交回左窗 Agent 闭环。</p></div>
  </div>

  <div class="sec-lbl"><span class="dot"></span>七大核心功能递进主线（全部配左 AI 对话窗 + 右 1440px 最新源码实拍双视窗截图）</div>

  <div class="pillars">
    <div class="p-card">
      <div>
        <div class="p-num">功能 ① · 诚信护栏</div>
        <div class="p-title">只读晶核与编译期防坑审计</div>
        <div class="p-pain">痛点：静态 PNG 藏掉丢行、别名与绘图参数。</div>
        <div class="p-feat">R 一键出晶核；自动触发 <b>482→20 筛选漏斗</b>、零 RStudio 查源码、谦逊「绘图未篡改」边界声明。</div>
      </div>
      <div class="p-foot">ibd1 · FunnelStepBar</div>
    </div>

    <div class="p-card accent">
      <div>
        <div class="p-num">功能 ② · 活图语法</div>
        <div class="p-title">自动能力包与保分母交互</div>
        <div class="p-pain">痛点：改阈值、查亚簇要反复重跑 R 脚本。</div>
        <div class="p-feat"><b>gloss-living/v1</b> 自动点亮进化树枝热区、DCA 滑块<b>只退暗不删点</b>、样本量防伪对比卡、纯净原始表。</div>
      </div>
      <div class="p-foot">ibd5 · CladeHotspots</div>
    </div>

    <div class="p-card">
      <div>
        <div class="p-num">功能 ③ · 跨图认知</div>
        <div class="p-title">双图联动与三态认识论账本</div>
        <div class="p-pain">痛点：只报喜不报忧，跨图找样本靠肉眼。</div>
        <div class="p-feat">热图+网络并排钉选、十字准星、<b>反挑樱桃面板</b>强制并列「支持 / 已证伪 / 暂未测」与跨图足迹。</div>
      </div>
      <div class="p-foot">ibd3+4 · EpistemicTree</div>
    </div>

    <div class="p-card teal">
      <div>
        <div class="p-num">功能 ④ · 关系图 v2</div>
        <div class="p-title">跨图语义网与双雷达防雷</div>
        <div class="p-pain">痛点：加了 v2 新队列不知旧结论已过时或反号。</div>
        <div class="p-feat">实时缩略图可拖拽重路由；自动识别 <b>v2 派生</b>、<b>宏微展开</b>、<b>跨图符号反转</b>与<b>双哈希假说过时</b>。</div>
      </div>
      <div class="p-foot">7 图 · SignFlip + Stale</div>
    </div>

    <div class="p-card accent">
      <div>
        <div class="p-num">功能 ⑤ · 零失真修图</div>
        <div class="p-title">色盲卷帘、白边精修与重放</div>
        <div class="p-pain">痛点：AI/PS 移歪数据点、扩队列配色全白调。</div>
        <div class="p-feat">一键色盲双栏 + <b>⇆ 全彩卷帘</b>、死保 KM 删失 +、白边零鬼影避让、36→46 例 <b>2 秒无损重放</b>。</div>
      </div>
      <div class="p-foot">Δ=0.000pt · Replay v2</div>
    </div>

    <div class="p-card teal">
      <div>
        <div class="p-num">功能 ⑥ · 一核多态</div>
        <div class="p-title">期刊「组图版」与「叙事版」</div>
        <div class="p-pain">痛点：论文附件与组会 PPT 割裂、图注是死文字。</div>
        <div class="p-feat">拼版代数生成 <b>A/B/C/D 交互组图 + 活体图注胶囊</b>；一键切入 <b>4 步叙事版</b>同步驱动双图汇报。</div>
      </div>
      <div class="p-foot">Plate + Scrolly Story</div>
    </div>

    <div class="p-card">
      <div>
        <div class="p-num">功能 ⑦ · 离线闭环</div>
        <div class="p-title">1.12 MB 活图与 2 KB 回执</div>
        <div class="p-pain">痛点：导师断网没装 R，批注意见全靠截图口述。</div>
        <div class="p-feat">原生 Gzip 瘦身 <b>1.12 MB</b>（单图 713 KB）；高铁断网落钉导出 <b>1.6 KB 回执</b>，回传 Agent 合入翻绿。</div>
      </div>
      <div class="p-foot">glt comment import</div>
    </div>
  </div>

  <div class="surf-bar">
    <div>
      <div class="sb-hdr">右窗顶栏热切换 · 四种交付形态</div>
      <div class="sb-sub">同一份只读 .gloss/ 对象空间，按使用场景自由换壳</div>
    </div>
    <div class="s-box"><strong>1. 工作台（workbench）</strong><span>双图并排、全彩卷帘、树枝热区、白边避让、底表与源码核查</span></div>
    <div class="s-box ok"><strong>2. 组图版（manuscript-plate）</strong><span>A/B/C/D 出版拼版、活体交互图注、内置阈值滑块、深浅主题</span></div>
    <div class="s-box amb"><strong>3. 叙事版（scrolly-story）</strong><span>左侧分步科学追问卡，右侧自动联动双图、视图与假说对撞</span></div>
    <div class="s-box purp"><strong>4. 关系图（figure-graph）</strong><span>跨图矢量拓扑、v2 演化、符号反转与双哈希过时预警直跳核验</span></div>
  </div>
</body>
</html>"""
    ctx = browser.new_context(viewport={"width": 1560, "height": 900}, device_scale_factor=2)
    p = ctx.new_page()
    p.set_content(doc, wait_until="load")
    p.wait_for_timeout(200)
    p.screenshot(path=str(out_path))
    ctx.close()


def _wait_settled(page: Page, ms: int = 750) -> None:
    """Wait generously for View Transitions & Motion stagger animations to settle 100%."""
    page.wait_for_timeout(ms)


def main() -> int:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for old_png in ASSETS_DIR.glob("*.png"):
        old_png.unlink()

    full_html = (IBD_DIR / "IBD_AntiTNF_MultiOmics_Living_Unit.gloss.html").resolve()
    assert full_html.is_file(), f"Missing {full_html}; run showcase/run_ibd_story_case.py first."

    # Clean any previous Prof. Xu comments before starting live server so Shots 1-9 stay pure pre-review
    for sub in ("ibd4_cohort_multiomics_heatmap.gloss.work", "ibd5_clostridia_ggtree.gloss.work"):
        cp = IBD_DIR / sub / "comments.json"
        if cp.is_file():
            data = json.loads(cp.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                data["items"] = [c for c in data["items"] if not str(c.get("comment_id", "")).startswith("CMT-XU-")]
                data["next_number"] = len(data["items"]) + 1
                cp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    proc, url = _start_gloss_server(IBD_DIR)
    errors: list[str] = []

    try:
        with sync_playwright() as pw:
            launch_kwargs: dict[str, Any] = {"headless": True}
            if Path(CHROME_EXEC).is_file():
                launch_kwargs["executable_path"] = CHROME_EXEC
            browser = pw.chromium.launch(**launch_kwargs)

            # ------------------------------------------------------------------
            # Fig 00: Feature-driven three-way roadmap
            # ------------------------------------------------------------------
            _render_fig00_gloss_feature_roadmap(browser, ASSETS_DIR / "fig00_gloss_feature_roadmap.png")
            print("[OK] fig00_gloss_feature_roadmap.png")

            def new_live_page(w: int = 1440, h: int = 900) -> tuple[Any, Page]:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
                pg = ctx.new_page()
                pg.on("pageerror", lambda err: errors.append(f"PAGEERROR: {err}"))
                pg.on(
                    "console",
                    lambda msg: (
                        errors.append(f"CONSOLE_ERR: {msg.text}")
                        if msg.type == "error" and "404 (Not Found)" not in msg.text
                        else None
                    ),
                )
                return ctx, pg

            def goto_workbench(pg: Page, target_url: str) -> None:
                pg.goto(target_url, wait_until="domcontentloaded")
                pg.wait_for_selector("#surface-switch", timeout=15000)
                if pg.locator("#board-deck .crystal-board").count() == 0 or not pg.locator("#board-deck .crystal-board").first.is_visible():
                    pg.locator('#surface-switch [data-surface="workbench"]').click()
                pg.wait_for_selector("#board-deck .crystal-board", state="visible", timeout=15000)
                _wait_settled(pg, 600)

            # ------------------------------------------------------------------
            # Fig 01 (Cap 1): Read-only Crystal, 482->20 FunnelStepBar & Guardrails
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            goto_workbench(page, url)
            _sdk(page, "focusFigure", {"figureId": "ibd1_mucosa_enrichment"})
            cb_btn = page.locator('.crystal-board [data-bvid="colorblind-safe"]')
            if cb_btn.count() > 0:
                cb_btn.first.click()
                _wait_settled(page, 400)
            _sdk(page, "selectEntities", {"entities": ["Oncostatin M receptor signaling", "OSM"]})
            _wait_settled(page, 650)
            raw1 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw1, ASSETS_DIR / "fig01_cap1_crystal_funnel_guardrails.png",
                badge="能力 ① · 只读晶核与诚信护栏",
                title="左窗自然语言指挥 Agent 建核排雷，右窗 Gloss 自动预警「筛选提示 · 482→20」并直出原始真值",
                status="ibd1 · FunnelStepBar · 色盲版 · 零代码审源码",
                right_title="工作台 · ibd1 黏膜富集晶核（漏斗披露 + n<3 防伪降级）",
                right_sub="localhost · 热同步",
                accent="#1d4e89",
                messages=[
                    {
                        "role": "user",
                        "badge": "禾",
                        "author": "沈禾（研二 · 湿实验）",
                        "time": "19:10",
                        "text": "我把 36 例 UC 肠黏膜差异表和小鼠粪菌数据放进目录了，帮我跑出通路富集图并打包成 Gloss 晶核。顺便查一下，为什么小鼠肠屏障漏了，表里的 ZO-1 和 Claudin-1 却没出现在图里？",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · AGENT TOOL CALLS",
                        "calls": [
                            "R: gloss(p1, upstream = df_482) -> ibd1.gloss",
                            "gloss_audit(ibd1) -> WARN: funnel 482 -> 20",
                            "gloss_query(raw) -> alias ZO-1->TJP1, Claudin-1->CLDN1",
                            "R: gseGO(14,820 genes) -> ibd2 (NES = -2.86)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "19:12",
                        "text": "已编译只读晶核 ibd1 并热同步到右窗 Gloss，审计抓出两点：\n1. 顶栏自动亮起「筛选提示 · 482→20」，透明披露截断口径；\n2. ZO-1 / Claudin-1 映射回 TJP1 / CLDN1 后发现 38 个紧连接基因全员温和下调，被硬阈值切掉——已补跑全排位 GSEA（ibd2，NES = -2.86）。",
                    },
                    {
                        "role": "note",
                        "title": "沈禾在右窗 Gloss 的零代码验收",
                        "text": "点中 Oncostatin M 气泡核对原始行（p.adj = 1.4e-12）与 482→20 漏斗，看到 n<3 自动降级防伪卡，再点开「绘图代码」核验 universe = 14,820。",
                    },
                ],
            )
            print("[OK] fig01_cap1_crystal_funnel_guardrails.png")

            # ------------------------------------------------------------------
            # Fig 02 (Cap 2): Living Figure Grammar (CladeHotspots + DCA CutoffGate + GroupContrastCard)
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            goto_workbench(page, url)
            if "编辑排版" in page.locator("#btn-ui-mode").inner_text():
                page.locator("#btn-ui-mode").click()
                _wait_settled(page, 350)
            _sdk(page, "focusFigure", {"figureId": "ibd5_clostridia_ggtree"})
            _wait_settled(page, 650)
            dots_loc = page.locator("#gloss-grammar-overlay [data-gk-tree-node]")
            for idx in range(dots_loc.count()):
                dots_loc.nth(idx).click(force=True)
                page.wait_for_timeout(120)
                txt = page.locator("#dock-scroll").inner_text()
                if "C_scindens_UC019" in txt and "6 成员" in txt:
                    break
            page.evaluate("() => { const t = document.getElementById('toast-msg'); if (t) t.classList.remove('show'); }")
            _wait_settled(page, 650)
            raw2 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw2, ASSETS_DIR / "fig02_cap2_living_grammar_clade_cutoff.png",
                badge="能力 ② · 活图语法与自动能力包",
                title="左窗指挥 Agent 用 gloss-living/v1 过六重门控，右窗进化树直点支系秒出亚簇与分布对比",
                status="gloss-living/v1 · CladeHotspots · CutoffGate · GroupContrastCard",
                right_title="工作台 · ibd5 梭菌进化树（树枝直点 + 保分母 DCA 滑块）",
                right_sub="projection: dim_unmatched",
                accent="#0284c7",
                messages=[
                    {
                        "role": "user",
                        "badge": "屿",
                        "author": "陈屿（博三 · 计算多组学）",
                        "time": "20:05",
                        "text": "把 28 株梭菌 ggtree 进化树编成晶核，然后按 gloss-living/v1 活图语法配一套合规交互：我要能直接点树枝查 baiCD 构成、拖 DCA 阈值，但严禁删点藏分母，也别胡乱拼自定义网页。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · LIVING GRAMMAR GATES",
                        "calls": [
                            "R: gloss(p5_ggtree) -> ibd5_clostridia_ggtree.gloss",
                            "gloss_artifact(put, kind='living_spec') -> 6/6 GATES PASS",
                            "  • has_trees=true -> auto-enable CladeHotspots",
                            "  • projection='dim_unmatched' (no mark deletion)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "20:06",
                        "text": "进化树晶核与活图语法规范已通过全部 6 重反滥用门控（常驻滑块 2/2 未超预算，严格执行「只退暗、不删点」）。\n右窗已在所有内部树枝节点挂载蓝色热区并同步挂出 DCA ≤ 18 µM 滑块，你可以直接点击任意支系。",
                    },
                    {
                        "role": "note",
                        "title": "陈屿在右窗 Gloss 的交互破案",
                        "text": "直点「分支节点 32」：6 株 C. scindens 100% 呈 baiCD_Deleted，右栏自动升格为分布对比卡，选中支 DCA 中位仅 6.5 µM（其余 40.40 µM，Δ = -33.90）。",
                    },
                ],
            )
            print("[OK] fig02_cap2_living_grammar_clade_cutoff.png")

            # ------------------------------------------------------------------
            # Fig 03 (Cap 3): Dual-Stage Cross-Highlighting + EpistemicBalanceTree + EntityMetroStrip
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            goto_workbench(page, url)
            _sdk(page, "focusFigure", {"figureId": "ibd3_axis_cnetplot"})
            _sdk(page, "focusFigure", {"figureId": "ibd4_cohort_multiomics_heatmap", "pin": True})
            _wait_settled(page, 500)
            _sdk(page, "selectEntities", {"entities": ["OSM", "NR1H4", "UC_019"]})
            _wait_settled(page, 500)
            page.evaluate("""() => {
              const sc = document.getElementById('dock-scroll');
              const epi = sc && sc.querySelector('[data-gk-mark="EpistemicBalanceTree"]');
              if (sc && epi) sc.scrollTop = Math.max(0, epi.offsetTop - 95);
            }""")
            _wait_settled(page, 500)
            raw3 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw3, ASSETS_DIR / "fig03_cap3_dual_stage_epistemic.png",
                badge="能力 ③ · 双图联动与四层认识论账本",
                title="左窗指令 Agent 调台账回炉证伪批次偏倚，右窗双图十字聚光并强制三态并列反挑樱桃",
                status="EpistemicBalanceTree (反挑樱桃) · EntityMetroStrip · 双图互证",
                right_title="工作台 · ibd3 网络 + ibd4 热图双图并排与三态假说对撞",
                right_sub=".gloss.work/ · 只读源晶核零写入",
                accent="#0f766e",
                messages=[
                    {
                        "role": "user",
                        "badge": "禾",
                        "author": "沈禾（研二 · 湿实验）",
                        "time": "10:20",
                        "text": "医院刚质疑 UC_019 是冬季 Batch_2 批次偏倚！帮我调测序批次与 qPCR 台账回炉核验，顺便把网络图和 36 例热图并排起来——支持、证伪、没测到的全写进账本，千万别藏阴性结果。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · EPISTEMIC REVERIFICATION",
                        "calls": [
                            "gloss_work(add_evidence, EV-001: ibd_batch_baicd_qc.csv)",
                            "gloss_work(upsert_hypothesis, HYP-WINTER-BATCH-BIAS) -> REFUTES",
                            "gloss_work(upsert_hypothesis, HYP-BAICD-FXR-OSM-AXIS) -> SUPPORTS",
                            "gloss_work(upsert_hypothesis, HYP-CRYPT-FXR-IHC) -> UNMEASURED",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "10:22",
                        "text": "确定性回炉核查完成并已写入 .gloss.work/：\n• 冬季批次偏倚：三批次分布均匀（Fisher p = 0.74）→ 已排除/证伪（REFUTES）；\n• 菌群-FXR-OSM 轴：三方一致 → 数据支持（SUPPORTS）；\n• 隐窝 FXR 核蛋白免疫组化：队列无蛋白列 → 暂未测量（UNMEASURED）。",
                    },
                    {
                        "role": "note",
                        "title": "右窗 Gloss 的跨图互证与透明护栏",
                        "text": "网络图与热图同步十字高亮 OSM / UC_019，右侧反挑樱桃面板强制并列展示红绿黄三态假说及 6/7 图共享足迹。",
                    },
                ],
            )
            print("[OK] fig03_cap3_dual_stage_epistemic.png")

            # ------------------------------------------------------------------
            # Fig 04 (Cap 4): Semantic Graph v2.0 (`关系图` surface)
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_selector("#surface-switch", timeout=15000)
            page.locator('#surface-switch [data-surface="figure-graph"]').click()
            page.wait_for_selector(".fgraph-board .fgraph-node", timeout=8000)
            _wait_settled(page, 1100)
            raw4 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw4, ASSETS_DIR / "fig04_cap4_semantic_graph_v2.png",
                badge="能力 ④ · 跨图语义关系图 v2.0",
                title="左窗让 Agent 派生 46 例 v2 晶核并建网扫雷，右窗「关系图」自动抓出符号反转与假说过时",
                status="figure-graph · derived_from · expands_to · SignFlip · Dual-Hash Stale",
                right_title="关系图 · 全课题 7 颗晶核语义拓扑与双雷达防雷",
                right_sub="Graph v2.0.0 · 7 图 / 11 关系",
                accent="#6d28d9",
                messages=[
                    {
                        "role": "user",
                        "badge": "屿",
                        "author": "陈屿（博三 · 计算多组学）",
                        "time": "14:15",
                        "text": "兄弟医院补来 10 例外部验证患者（UC_037–UC_046）！帮我基于 ibd4 派生编译 46 例 v2 晶核，重建跨图语义图谱 v2.0——帮我扫一遍有没有跨版本反号或需要重审的旧假说。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · SEMANTIC GRAPH v2.0",
                        "calls": [
                            "R: gloss(ht_v2, parent = b4) -> ibd4_v2.gloss",
                            "gloss_graph(build) -> 7 figs, 11 rels, 1 bridge",
                            "  • derived_from: ibd4_v2 -> ibd4",
                            "  • alerts: 2 sign_flips, 3 stale_hypotheses",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "14:17",
                        "text": "46 例派生晶核与 Graph v2.0.0 已就绪，双雷达自动抓出两类预警（我保留原样等你核验）：\n1. 双哈希审计：旧图 3 项假说因 v2 派生标为「待在新版复核」；\n2. 符号反转：OSMR @ UC_010（1.04 → -2.04）与 S100A8 @ UC_025 反号。",
                    },
                    {
                        "role": "note",
                        "title": "右窗 Gloss「关系图」一键穿透核验",
                        "text": "7 颗矢量缩略图自动连成展开/派生拓扑，节点可拖拽重路由；点任意红字告警行直接跳回双图并排核清只是边界样本 Z-score 重中心化波动。",
                    },
                ],
            )
            print("[OK] fig04_cap4_semantic_graph_v2.png")

            # ------------------------------------------------------------------
            # Fig 05 (Cap 5a): Full-Color Curtain Diff (`⇆ 对比原图`) + Trust Receipt (Δ=0.000 pt)
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            goto_workbench(page, url)
            _sdk(page, "focusFigure", {"figureId": "ibd4_cohort_multiomics_heatmap"})
            _wait_settled(page, 450)
            page.locator('.crystal-board [data-bvid="gut_double_cb"]').first.click()
            _wait_settled(page, 400)
            page.locator('.crystal-board [data-bcurtain="1"]').first.click()
            _wait_settled(page, 450)
            page.locator("#dock-scroll button.chip", has_text="版本与核验").first.click()
            _wait_settled(page, 500)
            raw5 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw5, ASSETS_DIR / "fig05_cap5_curtain_and_trust.png",
                badge="能力 ⑤（上）· 受约束改版与全彩卷帘核验",
                title="左窗一句话让 Agent 批量转 Gut 双栏色盲版，右窗拉开全彩卷帘逐轨核对 Δ = 0.000 pt",
                status="Okabe-Ito 色盲安全 · 几何偏移 Δ = 0.000 pt · 源晶核只读零修改",
                right_title="工作台 · ibd4 双栏色盲版「⇆ 对比原图」全彩卷帘",
                right_sub="Fidelity Gate: PASS (0.000 pt)",
                accent="#0f766e",
                messages=[
                    {
                        "role": "user",
                        "badge": "屿",
                        "author": "陈屿（博三 · 计算多组学）",
                        "time": "15:30",
                        "text": "按 Gut 期刊双栏规范，帮我把 36 例多轨热图（ibd4）和 52 周生存曲线（ibd6）批量编译成 Okabe-Ito 色盲友好版。生存曲线必须护住全部删失 + 标记并核准 cohort_n = 36。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · SAFE VIEW COMPILER",
                        "calls": [
                            "gloss_compile_view(ibd4, profile='nature-double', okabe-ito) -> PASS",
                            "gloss_compile_view(ibd6, profile='nature-double', okabe-ito) -> PASS",
                            "gloss_verify_view -> Δ = 0.000 pt, legend bijection OK",
                            "gloss_audit(ibd6, claim='nrow==36') -> PASS (cohort_n=36)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "15:31",
                        "text": "两张主图的双栏色盲版均已通过数学保真门禁（数据坐标偏移 0.000 pt，所有删失 + 号完好，源 .gloss/ 零改动）。\n已在右窗挂好「⇆ 对比原图」全彩卷帘，方便你逐条注释轨亲自把关。",
                    },
                    {
                        "role": "note",
                        "title": "陈屿在右窗 Gloss 的全彩卷帘验真",
                        "text": "左右拖动卷帘分割线核对红绿原图与蓝橙色盲版图例 100% 同步；右栏「版本与核验」清晰展示 SHA-256 指纹与克制的几何核验边界声明。",
                    },
                ],
            )
            print("[OK] fig05_cap5_curtain_and_trust.png")

            # ------------------------------------------------------------------
            # Fig 06 (Cap 5b): Edit Mode Zero-Ghost White-Halo Auto-Repel + 46-Patient v2 Replay
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            goto_workbench(page, url)
            _sdk(page, "focusFigure", {"figureId": "ibd3_axis_cnetplot"})
            _sdk(page, "focusFigure", {"figureId": "ibd4_cohort_multiomics_heatmap_v2", "pin": True})
            _wait_settled(page, 500)
            v2_cb = page.locator('.crystal-board [data-bvid="gut_double_cb_v2"]')
            if v2_cb.count() > 0:
                v2_cb.first.click()
                _wait_settled(page, 400)
            page.locator('.crystal-board').first.click(position={"x": 40, "y": 14})
            _wait_settled(page, 300)
            if "审阅模式" in page.locator("#btn-ui-mode").inner_text():
                page.locator("#btn-ui-mode").click()
                _wait_settled(page, 400)
            deov = page.locator("#btn-auto-deoverlap")
            if deov.count() > 0:
                deov.click()
                _wait_settled(page, 500)
            page.evaluate("() => { const t = document.getElementById('toast-msg'); if (t) t.classList.remove('show'); }")
            _wait_settled(page, 500)
            raw6 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw6, ASSETS_DIR / "fig06_cap5_edit_mode_and_v2_replay.png",
                badge="能力 ⑤（下）· 零鬼影精修与 46 例无损重放",
                title="左窗让 Agent 2 秒把色盲版无损重放到 46 例新热图，右窗切入编辑模式一键拉开白边字",
                status="审阅/编辑双态分离 · 白边锁步零鬼影 · glt view replay (36→46 例)",
                right_title="工作台 · ibd3 编辑排版白边避让 + ibd4_v2 46 例重放",
                right_sub="canvas_edits.json · Δ=0.000 pt",
                accent="#0369a1",
                messages=[
                    {
                        "role": "user",
                        "badge": "屿",
                        "author": "陈屿（博三 · 计算多组学）",
                        "time": "16:10",
                        "text": "把刚才调好的双栏色盲规范直接重放到 46 例 v2 外部验证热图上，样本列序全洗牌了别让我重调。另外网络图几处重叠标签留给沈禾在画布里亲手微调。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · SEMANTIC VIEW REPLAY",
                        "calls": [
                            "gloss_replay_view(spec=gut_double_cb.json, on=ibd4_v2)",
                            "  • matched semantic keys across 46 reshuffled cols",
                            "  • Batch_ExtVal track styled automatically",
                            "  • gate_status = PASS (elapsed 1.8s, Δ = 0.000 pt)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "16:10",
                        "text": "2 秒完成 36→46 例外部验证热图无损重放（gut_double_cb_v2），已并排摆在右窗右侧。\nibd3 网络图的 18 处白边描边标签已自动聚类锁定，切入「编辑排版」一键避让不会出鬼影，底层数据节点已物理锁死。",
                    },
                    {
                        "role": "note",
                        "title": "沈禾在右窗 Gloss 的原位零鬼影精修",
                        "text": "顶栏切入「编辑排版」轻点「自动拉开重叠文字」，18 组白边同步避让、数据节点分毫不差；修改实时存入 .gloss.work/canvas_edits.json。",
                    },
                ],
            )
            print("[OK] fig06_cap5_edit_mode_and_v2_replay.png")

            # ------------------------------------------------------------------
            # Fig 07 (Cap 6a): Complete Manuscript Plate (`组图版`) — Topbar + A/B/C/D + Sliders + Living Legend!
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 1480)
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_selector("#surface-switch", timeout=15000)
            page.locator('#surface-switch [data-surface="manuscript-plate"]').click()
            page.wait_for_selector(".plate-paper .plate-panel", timeout=10000)
            _wait_settled(page, 1000)
            p_cb = page.locator('.plate-panel[data-plate-fig="ibd4_cohort_multiomics_heatmap"] [data-pvid="gut_double_cb"]')
            if p_cb.count() > 0:
                p_cb.first.click()
                _wait_settled(page, 700)
            fit_h = page.evaluate("""() => {
              const chip = document.querySelector('.gk-ref-chip.entity[data-ref-id="UC_019"]');
              if (chip) chip.click();
              window.scrollTo(0, 0);
              const lb = document.querySelector('.plate-legend-box');
              return lb ? Math.min(1560, Math.max(1280, Math.ceil(lb.getBoundingClientRect().bottom + 24))) : 1460;
            }""")
            page.set_viewport_size({"width": 1440, "height": int(fit_h)})
            _wait_settled(page, 600)
            raw7 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw7, ASSETS_DIR / "fig07_cap6_manuscript_plate_living_legend.png",
                badge="能力 ⑥（上）· 一核多态：期刊交互「组图版」",
                title="左窗一句话指挥 Agent 编排出版组图与活体图注，右窗自动排出 A/B/C/D 四联图并支持胶囊点亮",
                status="manuscript-plate · Living Figure Legend · Rank 虚线标尺 + DCA 滑块",
                right_title="组图版 · 出版级 A/B/C/D 拼版 + 零悬空活体交互图注",
                right_sub="layout: (ibd1|ibd2)/(ibd4|ibd5)",
                accent="#0f766e",
                raw_w=1440,
                raw_h=int(fit_h),
                messages=[
                    {
                        "role": "user",
                        "badge": "禾",
                        "author": "沈禾（研二 · 湿实验）",
                        "time": "17:40",
                        "text": "论文附件要交一张完整的四联主图，别让我再导出 PDF 去拼版了。帮我直接按 (ibd1 | ibd2) / (ibd4 | ibd5) 编成带活体交互图注的出版「组图版」——图注里的 UC_019、TJP1、OSM 和三条假说全做成能点亮原图的胶囊，再挂上 GSEA 排位标尺和 DCA 滑块。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · PLATE & CITATION GATE",
                        "calls": [
                            "gloss_artifact(put, kind='living_spec', surface='manuscript-plate')",
                            "  • parse_layout_algebra('(ibd1|ibd2)/(ibd4|ibd5)') -> 2x2 A-D",
                            "  • verify @figure / @entity / @hypothesis / @evidence -> 12/12 BOUND",
                            "  • verify in_coord ThresholdRule (Rank >= 12000) -> PASS",
                            "  • cognitive budget: in_coord 2/2, controls 2/2 -> PASS",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "17:41",
                        "text": "出版级「组图版」已编译通过全部 6 重语法门禁与图注零悬空引用核验：\n• 面板 A/B/C/D 自动按比例排布，面板 B 坐标系内同步绘出橙色虚线 ThresholdRule（Rank ≥ 12,000）；\n• 活体图注里全部 12 枚实体、图表、证据与假说胶囊均绑定真实晶核 ID，杜绝胡编引用；\n• 支持一键切换深浅主题，任意面板点「精修」可随时回到工作台。",
                    },
                    {
                        "role": "user",
                        "badge": "禾",
                        "author": "沈禾（研二 · 湿实验）",
                        "time": "17:42",
                        "text": "太省事了！我在右窗活体图注里刚点了一下 UC_019，面板 C 的热图整列和面板 D 的梭菌进化树立刻同时聚光，图注下面直接弹出了 Calprotectin = 1840 和 Batch_2 真值条！",
                    },
                    {
                        "role": "note",
                        "title": "一核多态的核心价值",
                        "text": "不复制一份数据、不重画一张图：左窗下达拼版与图注指令，Agent 过门禁落盘声明式规范，右窗实时渲染可交互出版组图并可一键导出离线网页。",
                    },
                ],
            )
            print("[OK] fig07_cap6_manuscript_plate_living_legend.png")

            # ------------------------------------------------------------------
            # Fig 08 (Cap 6b): Scrolly Story (`叙事版`) — 4-Step Lab Meeting Deck
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_selector("#surface-switch", timeout=15000)
            page.locator('#surface-switch [data-surface="scrolly-story"]').click()
            page.wait_for_selector(".story-wrap .story-step", timeout=8000)
            _wait_settled(page, 850)
            page.locator(".story-step").nth(2).click()
            _wait_settled(page, 850)
            raw8 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw8, ASSETS_DIR / "fig08_cap6_scrolly_story_deck.png",
                badge="能力 ⑥（下）· 一核多态：组会步进「叙事版」",
                title="左窗让 Agent 拆成 4 步组会叙事壳层，右窗告别死 PPT 实时联动双图与假说对撞",
                status="scrolly-story · 4 步完整发现链 · 实时矢量交互汇报",
                right_title="叙事版 · 4 步科学发现步进汇报（STEP 3 实时联动）",
                right_sub="surface: scrolly-story",
                accent="#b45309",
                messages=[
                    {
                        "role": "user",
                        "badge": "禾",
                        "author": "沈禾（研二 · 湿实验）",
                        "time": "18:05",
                        "text": "周一早会我要向全组汇报这篇 Gut 投稿进展，不想再截一堆静态图贴 PPT 了。帮我把刚才那套对象空间顺手拆成 4 步「叙事版」，每切一步自动切出对应双图并高亮关键基因和假说。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · SCROLLY STORY COMPILER",
                        "calls": [
                            "gloss_artifact(update, ibd-living-plate-spec.steps[1..4])",
                            "  • STEP 1: ibd1 + ibd2 (TJP1, OCLN, NR1H4)",
                            "  • STEP 2: ibd5 + ibd3 (C_scindens_UC019, OSM)",
                            "  • STEP 3: ibd4 + ibd5 (UC_019, HYP-WINTER-BATCH-BIAS)",
                            "  • STEP 4: ibd6 + ibd4_v2 (46-patient replay)",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "18:06",
                        "text": "4 步科学叙事壳层已挂入同一份活图规范。顶栏切到「叙事版」即可按步开讲——每步文字里的实体与证据胶囊均保持实时联动，台下提问随时点「精修」穿透原表。",
                    },
                    {
                        "role": "note",
                        "title": "右窗 Gloss 组会现场效果",
                        "text": "切至 STEP 3，右侧自动并排热图（色盲版）与梭菌树并聚光 UC_019 / OSM，下方铺开三态假说对撞卡，零截图零返工。",
                    },
                ],
            )
            print("[OK] fig08_cap6_scrolly_story_deck.png")

            # ------------------------------------------------------------------
            # Fig 09 (Cap 7a): Pure Offline `file://` Opening (1.12 MB) + Cross-Surface `#offline-review-bar`!
            # ------------------------------------------------------------------
            ctx, page = new_live_page(1440, 900)
            page.goto(f"file://{full_html}", wait_until="domcontentloaded")
            page.wait_for_selector(".plate-paper .plate-panel", timeout=15000)
            _wait_settled(page, 1000)
            p_cb2 = page.locator('.plate-panel[data-plate-fig="ibd4_cohort_multiomics_heatmap"] [data-pvid="gut_double_cb"]')
            if p_cb2.count() > 0:
                p_cb2.first.click()
                _wait_settled(page, 600)
            page.locator('.plate-panel[data-plate-fig="ibd5_clostridia_ggtree"] [data-gloss-role="data_mark"]').first.click(force=True)
            page.wait_for_selector("#btn-cap-comment", timeout=5000)
            page.locator("#btn-cap-comment").click()
            page.wait_for_selector("#inp-cp-body", timeout=5000)
            page.locator("#inp-cp-body").fill("许教授（高铁终审）：UC_019 对应的 baiCD 缺失支与热图高度吻合，请补充外部 10 例患者入组前 8 周抗生素暴露核实，并在讨论段写明 FXR 蛋白免疫组化边界。")
            page.locator("#btn-cp-save").click()
            page.wait_for_selector("#offline-review-bar", state="visible", timeout=5000)
            page.evaluate("""() => {
              const t = document.getElementById('toast-msg'); if (t) t.classList.remove('show');
              const sh = document.getElementById('surface-host');
              if (sh) sh.scrollTop = 340;
            }""")
            _wait_settled(page, 700)
            raw9 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw9, ASSETS_DIR / "fig09_cap7_offline_plate_review_bar.png",
                badge="能力 ⑦（上）· 1.12 MB 离线活图断网终审",
                title="导师高铁断网脱离 AI 工作台：双击微信里的 1.12 MB 活图审阅落钉，一键导出 1.6 KB 回执",
                status="file:// 零网络零 R · Gzip 1.12 MB · 离线草稿防丢 · 导出回执 (.json)",
                left_badge="高铁断网 · 微信群文件流转",
                left_sub="零网络 · 零 R · 无需 AI 窗口",
                right_title="浏览器本地 file:// 打开的 1.12 MB 自包含离线活图",
                right_sub="DecompressionStream(gzip)",
                accent="#0f766e",
                offline_mode=True,
                messages=[
                    {
                        "role": "user",
                        "badge": "屿",
                        "author": "陈屿（昨晚发进课题组微信群）",
                        "time": "20:15",
                        "text": "许教授，已让 AI 助手把全套 7 图多组学活图压到 1.12 MB，明天高铁断网直接双击就能在浏览器里交互查数和落批注。",
                    },
                    {
                        "role": "file",
                        "icon": "🌐",
                        "filename": "IBD_AntiTNF_MultiOmics_Living_Unit.gloss.html",
                        "meta": "1.12 MB · 7 颗矢量晶核 + 原表 + 代码 + 四态交互（原生 Gzip）",
                    },
                    {
                        "role": "user",
                        "badge": "许",
                        "author": "许教授（周六 09:35 出站恢复信号）",
                        "time": "09:35",
                        "text": "刚在隧道里全程断网审完全套组图，两条意见都直接钉在原图坐标上了。点顶栏导出了这个 1.6 KB 回执文件，你们直接扔给 AI 助手合入核查，今天就能投 Gut！",
                    },
                    {
                        "role": "file",
                        "icon": "📌",
                        "filename": "prof_xu_hsr_review.gloss-comments.json",
                        "meta": "1.6 KB (1,671 B) · 2 条带图元坐标的离线批注回执",
                    },
                    {
                        "role": "note",
                        "title": "为什么导师端不需要 AI 对话框？",
                        "text": "右窗纯静态网页独立运行于 file://，离线落钉自动暂存 localStorage 并浮现顶部回执横幅，彻底消除审稿门槛。",
                    },
                ],
            )
            print("[OK] fig09_cap7_offline_plate_review_bar.png")

            # ------------------------------------------------------------------
            # Fig 10 (Cap 7b): Real `glt comment import` + Resolved Green Pin!
            # ------------------------------------------------------------------
            receipt_obj = {
                "schema": "gloss-comments-receipt/v1",
                "exported_at": "2026-12-12T01:32:00Z",
                "source_mode": "offline_living_unit",
                "reviewer": "许教授",
                "figures": {
                    "ibd4_cohort_multiomics_heatmap": [
                        {
                            "comment_id": "CMT-XU-01",
                            "author": "许教授",
                            "created_at": "2026-12-12T01:26:00Z",
                            "status": "open",
                            "anchor": {
                                "kind": "element",
                                "point_pt": [278.0, 210.0],
                                "entities": ["UC_019", "OSM", "NR1H4"],
                            },
                            "messages": [
                                {
                                    "author": "许教授",
                                    "created_at": "2026-12-12T01:26:00Z",
                                    "body": "高铁离线终审确认双栏色盲版图例与 46 例重放一致。请核查 UC_019 基线 Mayo 内镜评分，并确认外部验证队 UC_037–UC_046 入组前 8 周均无广谱抗生素暴露。",
                                }
                            ],
                        }
                    ],
                    "ibd5_clostridia_ggtree": [
                        {
                            "comment_id": "CMT-XU-02",
                            "author": "许教授",
                            "created_at": "2026-12-12T01:30:00Z",
                            "status": "open",
                            "anchor": {
                                "kind": "element",
                                "point_pt": [392.0, 165.0],
                                "entities": ["C_scindens_UC019"],
                            },
                            "messages": [
                                {
                                    "author": "许教授",
                                    "created_at": "2026-12-12T01:30:00Z",
                                    "body": "C_scindens_UC019 的 baiCD 缺失单系支很清晰，请在讨论局限段明确交代隐窝底部 FXR 核转位免疫组化尚属未测边界。",
                                }
                            ],
                        }
                    ],
                },
            }
            receipt_path = IBD_DIR / "prof_xu_hsr_review.gloss-comments.json"
            receipt_path.write_text(json.dumps(receipt_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            receipt_bytes = receipt_path.stat().st_size

            imp_res = import_comments(IBD_DIR, receipt_path)
            assert imp_res["ok"], f"import_comments failed: {imp_res}"

            reply_comment(
                IBD_DIR / "ibd4_cohort_multiomics_heatmap.gloss",
                "CMT-XU-01",
                "已对照临床原表复核：UC_019 基线 Mayo 内镜评分 = 3 分、baiCD qPCR 40 循环未检出；外部验证队 UC_037–UC_046 全部 10 例入组前 8 周均无广谱抗生素暴露，已写入方法与图注。",
                author="陈屿 & 沈禾",
                resolve=True,
            )
            reply_comment(
                IBD_DIR / "ibd5_clostridia_ggtree.gloss",
                "CMT-XU-02",
                "已按意见在讨论局限段明确标注 HYP-CRYPT-FXR-PROTEIN-IHC 为未测蛋白边界，不作越界外推。",
                author="陈屿 & 沈禾",
                resolve=True,
            )

            proc.terminate()
            proc.wait(timeout=5)
            proc, url2 = _start_gloss_server(IBD_DIR)

            ctx, page = new_live_page(1440, 900)
            goto_workbench(page, url2)
            _sdk(page, "focusFigure", {"figureId": "ibd4_cohort_multiomics_heatmap"})
            _wait_settled(page, 450)
            page.locator('.crystal-board [data-bvid="gut_double_cb"]').first.click()
            _wait_settled(page, 400)
            page.locator('#dock-tabs [data-dock-tab="comments"]').click()
            _wait_settled(page, 400)
            show_res_btn = page.locator("#dock-scroll button", has_text="显示已解决图钉")
            if show_res_btn.count() > 0:
                show_res_btn.first.click()
                _wait_settled(page, 400)
            raw10 = page.screenshot()
            ctx.close()
            _frame_dual_workbench(
                browser, raw10, ASSETS_DIR / "fig10_cap7_receipt_merged_resolved.png",
                badge="能力 ⑦（下）· ~1.6 KB 批注回执合入与定稿",
                title=f"左窗沈禾将 {receipt_bytes / 1024:.1f} KB 导师回执交给 Agent 合入核表，右窗图钉翻绿且源晶核零改动",
                status=f"回执仅 {receipt_bytes:,} B · .gloss.work 落盘 · .gloss 只读零触碰 · 绘图未篡改",
                right_title="工作台 · 离线批注合入闭环（图钉翻绿 + 绘图未篡改）",
                right_sub="glt comment import · PASS",
                accent="#047857",
                messages=[
                    {
                        "role": "user",
                        "badge": "禾",
                        "author": "沈禾（研二 · 湿实验）",
                        "time": "09:38",
                        "text": "许教授刚发回 1.6 KB 的高铁批注回执 prof_xu_hsr_review.gloss-comments.json！帮我无损合进工作区，查一下临床台账确认 UC_019 的 Mayo 评分和外部 10 例患者抗生素暴露记录，回复翻绿后再跑一次投前全量审计。",
                    },
                    {
                        "role": "tools",
                        "header": "GLOSS MCP · RECEIPT IMPORT & AUDIT",
                        "calls": [
                            f"gloss_comment(import, 1671 B) -> +2 threads (ibd4, ibd5)",
                            "gloss_query(clinical_qc) -> Mayo=3, ext 10/10 abx-free",
                            "gloss_comment(reply, resolve=True) -> CMT-XU-01/02 GREEN",
                            "gloss_audit(all 7 crystals) -> SHA-256 & geometry PASS",
                        ],
                    },
                    {
                        "role": "agent",
                        "time": "09:40",
                        "text": "导师回执已幂等合入 .gloss.work/comments.json（7 颗只读 .gloss/ 晶核零改动）。\n临床原表已核清并署名答复，两条空间图钉均已翻绿解决，全量投前 SHA-256 与几何保真校验 PASS，可以正式投向 Gut！",
                    },
                    {
                        "role": "note",
                        "title": "右窗 Gloss 终审闭环落地",
                        "text": "热图上绿钩图钉精准钉在 UC_019 锚点，右栏完整留存「许教授 → 陈屿 & 沈禾」审改链路，顶栏「绘图未篡改」稳守绿灯。",
                    },
                ],
            )
            print(f"[OK] fig10_cap7_receipt_merged_resolved.png (receipt={receipt_bytes} bytes)")

            browser.close()
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    assert not errors, "Browser errors during live screenshot capture:\n" + "\n".join(errors)
    print(f"ALL 11 DUAL-WINDOW HIDPI VISUALS SAVED TO {ASSETS_DIR} (0 console/page errors)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
