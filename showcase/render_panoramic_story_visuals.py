#!/usr/bin/env python3
"""Render 8 fresh HiDPI dual-window visuals using the LATEST gloss-tools canvas & engine
for the unified panoramic story (docs/stories/gloss-panoramic-story-latest.md).

All right-hand panels are 100% live Chromium screenshots of the freshly rebuilt
packages/canvas/index.html (Review/Edit dual-mode, Curtain Diff, zero-focus-loss
business tables, humble geometry shield, 85%+ gzip offline living units, 1.22 KB
.gloss-comments.json receipt loop).
"""

from __future__ import annotations

import base64
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

from playwright.sync_api import Browser, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT / "docs" / "stories" / "assets" / "panoramic"
CHROME_EXEC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

sys.path.insert(0, str(ROOT / "packages" / "engine" / "src"))
from gloss_tools.comments import import_comments, reply_comment  # noqa: E402
from gloss_tools.living_unit import export_living_unit  # noqa: E402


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
                  <div class="t-hdr">{e(m.get('header', 'AGENT TOOL CALLS · LATEST GLOSS'))}</div>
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
                    <span class="avatar ai-av">{e(m.get('badge', 'AI'))}</span>
                    <span class="b-name">{e(m.get('author', 'AI 科研搭档 (连接最新 Gloss 空间)'))}</span>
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
                  <div class="n-hdr">✦ {e(m.get('title', '最新版 Gloss 实景验收亮点'))}</div>
                  <div class="n-txt">{e(m['text'])}</div>
                </div>
                """
            )

    left_badge = spec.get("left_badge", "视窗 A · 人类指挥 × AI Agent")
    left_sub = spec.get("left_sub", "CLI / MCP 协同")
    right_badge = spec.get("right_badge", "视窗 B · 最新版 Gloss 实机画布")
    right_sub = spec.get("right_sub", "纯静态审阅/编辑双态容器")
    accent = spec.get("accent", "#1d4ed8")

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
    background: {accent}; color: #f8fafc; font-weight: 700; font-size: 12.5px;
    padding: 4px 12px; border-radius: 999px; letter-spacing: 0.2px;
  }}
  .top-title {{ font-size: 15.5px; font-weight: 700; color: #f8fafc; }}
  .status-pill {{
    border: 1px solid #14532d; background: rgba(16, 185, 129, 0.12);
    color: #34d399; font-size: 12px; font-weight: 600;
    padding: 5px 14px; border-radius: 999px;
    display: flex; align-items: center; gap: 7px;
  }}
  .s-dot {{ width: 7px; height: 7px; border-radius: 50%; background: #10b981; }}
  .workspace {{
    flex: 1; display: grid; grid-template-columns: 495px 1fr;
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
    background: #1e3a8a; color: #93c5fd; font-size: 11.2px; font-weight: 700;
    padding: 3px 9px; border-radius: 99px; margin-right: 6px;
  }}
  .ph-sub {{ font-size: 11.2px; color: #64748b; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .chat-scroll {{
    flex: 1; padding: 13px; display: flex; flex-direction: column; gap: 10px; overflow: hidden;
  }}
  .bubble {{ border-radius: 11px; padding: 10px 12px; font-size: 12.6px; line-height: 1.54; }}
  .user-b {{ background: #182338; border: 1px solid #2b3b59; }}
  .ai-b {{ background: #131d2e; border: 1px solid #233148; }}
  .b-hdr {{ display: flex; align-items: center; gap: 8px; margin-bottom: 5px; }}
  .avatar {{
    width: 22px; height: 22px; border-radius: 50%; font-size: 10.5px; font-weight: 800;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .u-av {{ background: #2563eb; color: #fff; }}
  .ai-av {{ background: #059669; color: #fff; }}
  .b-name {{ font-weight: 700; font-size: 12px; color: #f1f5f9; }}
  .b-time {{ margin-left: auto; font-size: 10.8px; color: #64748b; }}
  .b-txt {{ color: #dbe4f0; }}
  .tool-b {{
    background: #0c1320; border: 1px solid #1e3a5f;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11.1px;
    padding: 8px 11px;
  }}
  .t-hdr {{ color: #60a5fa; font-weight: 700; font-size: 10.5px; margin-bottom: 4px; letter-spacing: 0.35px; }}
  .t-line {{ color: #34d399; line-height: 1.5; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .note-b {{
    background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.34);
    margin-top: auto;
  }}
  .n-hdr {{ color: #34d399; font-weight: 700; font-size: 11.6px; margin-bottom: 4px; }}
  .n-txt {{ color: #d1fae5; font-size: 12px; line-height: 1.48; }}
  .chat-input-bar {{
    height: 40px; margin: 0 12px 12px 12px; padding: 0 10px 0 13px;
    border-radius: 9px; background: #0d1320; border: 1px solid #222e42;
    display: flex; align-items: center; justify-content: space-between;
    color: #64748b; font-size: 11.5px;
  }}
  .send-btn {{
    background: #1d4ed8; color: #fff; font-size: 11.2px; font-weight: 600;
    padding: 4px 11px; border-radius: 6px; white-space: nowrap; flex-shrink: 0;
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
    background: #065f46; color: #d1fae5; font-size: 11.2px; font-weight: 700;
    padding: 3px 9px; border-radius: 99px; margin-right: 8px;
  }}
  .ph-r-title {{ font-size: 13px; font-weight: 700; color: #0f172a; }}
  .ph-r-sub {{ font-size: 11.2px; color: #475569; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .canvas-frame {{
    flex: 1; background: #eef2f6; display: flex; align-items: center; justify-content: center;
    overflow: hidden; padding: 0;
  }}
  .canvas-frame img {{
    width: 100%; height: 100%; object-fit: contain; background: #eef2f6; display: block;
  }}
</style>
</head>
<body>
  <div class="top-chrome">
    <div class="tc-left">
      <div class="dots"><span class="dot d-r"></span><span class="dot d-y"></span><span class="dot d-g"></span></div>
      <span class="step-pill">{e(spec['step_pill'])}</span>
      <span class="top-title">{e(spec['top_title'])}</span>
    </div>
    <div class="status-pill"><span class="s-dot"></span>{e(spec['status_pill'])}</div>
  </div>
  <div class="workspace">
    <div class="pane-left">
      <div class="pane-hdr">
        <div><span class="ph-badge-a">{e(left_badge)}</span></div>
        <span class="ph-sub">{e(left_sub)}</span>
      </div>
      <div class="chat-scroll">{''.join(msgs_html)}</div>
      <div class="chat-input-bar">
        <span>{e(spec.get('input_hint', '在左窗用自然语言追问，或在右窗直接点图、插图钉、拉卷帘…'))}</span>
        <span class="send-btn">{e(spec.get('input_btn', '发送 ↵'))}</span>
      </div>
    </div>
    <div class="pane-right">
      <div class="pane-hdr-r">
        <div><span class="ph-badge-b">{e(right_badge)}</span><span class="ph-r-title">{e(spec['right_title'])}</span></div>
        <span class="ph-r-sub">{e(right_sub)}</span>
      </div>
      <div class="canvas-frame"><img src="data:image/png;base64,{b64}" alt="Live Gloss Canvas"/></div>
    </div>
  </div>
</body>
</html>"""


def _render_html_to_png(browser: Browser, html_str: str, out_path: Path, width: int = 1640, height: int = 920) -> None:
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2)
    p = ctx.new_page()
    p.set_content(html_str, wait_until="load")
    p.wait_for_timeout(200)
    p.screenshot(path=str(out_path))
    ctx.close()


def _render_fig00_panorama(browser: Browser, out_path: Path) -> None:
    html_str = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 28px 32px;
    width: 1640px; height: 920px;
    background: linear-gradient(155deg, #f8fafc 0%, #eff6ff 55%, #f0fdf4 100%);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", sans-serif;
    color: #0f172a;
    display: flex; flex-direction: column; gap: 18px;
  }
  .hdr { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #cbd5e1; padding-bottom: 14px; }
  .h-title { font-size: 28px; font-weight: 800; color: #0f172a; letter-spacing: -0.4px; }
  .h-sub { font-size: 14.5px; color: #475569; margin-top: 4px; }
  .h-badge { background: #0f172a; color: #f8fafc; font-size: 13px; font-weight: 700; padding: 7px 15px; border-radius: 999px; }
  .row-arch { display: grid; grid-template-columns: 1.05fr 1.35fr 1.05fr; gap: 16px; }
  .card {
    background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 14px; padding: 16px 18px;
    box-shadow: 0 6px 20px rgba(15,23,42,0.05);
  }
  .card.core { border-color: #1d4ed8; background: linear-gradient(180deg, #ffffff 0%, #eff6ff 100%); }
  .card.green { border-color: #059669; background: linear-gradient(180deg, #ffffff 0%, #ecfdf5 100%); }
  .c-kicker { font-size: 11.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.6px; color: #1d4ed8; margin-bottom: 6px; }
  .card.green .c-kicker { color: #047857; }
  .c-h { font-size: 17px; font-weight: 800; margin-bottom: 8px; color: #0f172a; }
  .c-list { margin: 0; padding-left: 18px; font-size: 13.2px; line-height: 1.62; color: #334155; }
  .c-list li { margin-bottom: 4px; }
  .pill-bar { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 10px; }
  .pill { font-size: 11.5px; font-weight: 700; padding: 3px 9px; border-radius: 99px; background: #e2e8f0; color: #1e293b; }
  .pill.b { background: #dbeafe; color: #1e40af; }
  .pill.g { background: #d1fae5; color: #065f46; }
  .pill.a { background: #fef3c7; color: #92400e; }
  .sec-title { font-size: 15.5px; font-weight: 800; color: #1e293b; display: flex; align-items: center; gap: 8px; margin-top: 2px; }
  .sec-dot { width: 10px; height: 10px; border-radius: 3px; background: #1d4ed8; }
  .grid7 { display: grid; grid-template-columns: repeat(7, 1fr); gap: 10px; flex: 1; }
  .sc {
    background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 12px; padding: 12px 11px;
    display: flex; flex-direction: column; justify-content: space-between;
    box-shadow: 0 4px 12px rgba(15,23,42,0.04);
  }
  .sc.red { border-color: #d97706; background: linear-gradient(180deg, #fffbeb 0%, #ffffff 100%); }
  .sc-num { font-size: 11px; font-weight: 800; color: #2563eb; margin-bottom: 3px; }
  .sc.red .sc-num { color: #b45309; }
  .sc-t { font-size: 13.6px; font-weight: 800; color: #0f172a; line-height: 1.32; margin-bottom: 6px; }
  .sc-role { font-size: 11.2px; font-weight: 700; color: #475569; background: #f1f5f9; padding: 2px 7px; border-radius: 6px; width: fit-content; margin-bottom: 7px; }
  .sc-desc { font-size: 11.8px; line-height: 1.5; color: #334155; flex: 1; }
  .sc-metric { margin-top: 8px; padding-top: 7px; border-top: 1px dashed #cbd5e1; font-size: 11.2px; font-weight: 700; color: #047857; }
  .sc.red .sc-metric { color: #b45309; }
  .foot-strip {
    background: #0f172a; color: #e2e8f0; border-radius: 12px; padding: 12px 20px;
    display: flex; justify-content: space-between; align-items: center; font-size: 13.2px;
  }
  .fs-k { color: #38bdf8; font-weight: 800; }
  .fs-v { color: #34d399; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
</style>
</head>
<body>
  <div class="hdr">
    <div>
      <div class="h-title">最新版 Gloss × Gloss-Tools 全景架构与七大场景推演总图</div>
      <div class="h-sub">核必须窄、硬、稳定、零猜测（只读 .gloss/） · 出口必须宽、活、诚实、零门槛审阅（审阅/编辑双态画布 + 2 KB 离线回执闭环）</div>
    </div>
    <div class="h-badge">Latest Release · 2026 完整优化版</div>
  </div>

  <div class="row-arch">
    <div class="card">
      <div class="c-kicker">01 · 只读源晶核（硬核层）</div>
      <div class="c-h">R 绘图零重绘捕获 · SHA-256 锁死</div>
      <ul class="c-list">
        <li>全覆盖 ggplot2 / ggtree / enrichplot / ComplexHeatmap / oncoPrint / pheatmap / circlize / survminer / ggbreak</li>
        <li>同步冻结原始表、入图筛选漏斗（data_funnel）、基因/样本行血缘、树拓扑（clade_sha256）与完整绘图代码</li>
        <li>只读不可篡改：任何排版、讨论、证据均隔离在旁侧目录</li>
      </ul>
      <div class="pill-bar"><span class="pill b">.gloss/ 只读核</span><span class="pill">data_funnel</span><span class="pill">clade_sha256</span></div>
    </div>

    <div class="card core">
      <div class="c-kicker">02 · 最新版双态智能画布（全面重构）</div>
      <div class="c-h">审阅模式 vs 编辑模式 · 科研人话 · 诚实绿盾</div>
      <ul class="c-list">
        <li><strong>离线默认清爽「审阅模式」</strong>：一等版本胶囊 + <strong>⇆ 对比原图</strong>全彩卷帘；点图直出核心业务指标与人性化跨图足迹</li>
        <li><strong>纯净数据表零失焦</strong>：连续搜毒株/基因不掉焦点，默认隐藏 built_layer* 与内部几何列</li>
        <li><strong>谦逊严谨「绘图未篡改」</strong>：明示仅验渲染几何与文件，绝不替上游实验设计与统计检验背书</li>
        <li><strong>14 寸窄屏反邮票化</strong>：双图并排自动收起边栏 + 专注看图 + 中文工具栏（批注 / 框选 / 标注）</li>
      </ul>
      <div class="pill-bar"><span class="pill b">审阅/编辑双态</span><span class="pill b">⇆ 卷帘对比</span><span class="pill g">绘图未篡改</span><span class="pill a">256层白边零鬼影</span></div>
    </div>

    <div class="card green">
      <div class="c-kicker">03 · 轻量离线交付与 2 KB 审稿闭环</div>
      <div class="c-h">85%+ Gzip 瘦身 · 微信直传 · 一键合入</div>
      <ul class="c-list">
        <li>主图去重 + 副图瘦身 + 原生 Gzip 载荷：8 图全集 <strong>17.97 MB → 2.34 MB</strong>，单图审阅包仅 <strong>601–628 KB</strong></li>
        <li>导师高铁断网即可插图钉、导出仅 <strong>1.22 KB</strong> 的 <code>.gloss-comments.json</code> 批注回执（带草稿防丢保护）</li>
        <li>学生端拖入画布或运行 <code>glt comment import</code> 幂等合并至 <code>.gloss.work/</code>，完成人×图×AI×导师终审闭环</li>
      </ul>
      <div class="pill-bar"><span class="pill g">单图 ~620 KB</span><span class="pill g">回执 1.22 KB</span><span class="pill">glt comment import</span></div>
    </div>
  </div>

  <div class="sec-title"><span class="sec-dot"></span>全仓库七大场景推演故事谱系（全部收敛进本卷 72 小时全景综合实录）</div>

  <div class="grid7">
    <div class="sc">
      <div>
        <div class="sc-num">场景 01 · 零门槛入门</div>
        <div class="sc-t">56 家咖啡店促销悬案</div>
        <div class="sc-role">通用经营复盘</div>
        <div class="sc-desc">10 秒看懂 ylim 静默吞店（OOB X-Ray）、回查底表证伪冷链晚点、跨热图抓爆单排班缺口与汇报稿纠错。</div>
      </div>
      <div class="sc-metric">showcase/output · 7 晶核</div>
    </div>

    <div class="sc">
      <div>
        <div class="sc-num">场景 02 · 湿实验破案</div>
        <div class="sc-t">林小满·组会前夜 40 分钟</div>
        <div class="sc-role">神经免疫研二</div>
        <div class="sc-desc">NatMed 2024 脑巨噬 5 图：插图钉辟谣妊娠通路、挡住缺氧 Jaccard 5.9% 误读、一键中文译层、30 秒零鬼影修 cnetplot。</div>
      </div>
      <div class="sc-metric">5.06 MB → 820 KB (-84%)</div>
    </div>

    <div class="sc">
      <div>
        <div class="sc-num">场景 03 · AI 时代学习</div>
        <div class="sc-t">林小满·七天学懂富集</div>
        <div class="sc-role">零代码学习者</div>
        <div class="sc-desc">黄灯揪出被吞基因 TREM2/CD71、双图并排秒懂 universe、拖动滑块教具吃透 GSEA（NES=-3.53）、零 RStudio 审源码。</div>
      </div>
      <div class="sc-metric">output_natmed · 7 日手记</div>
    </div>

    <div class="sc">
      <div>
        <div class="sc-num">场景 04 · 跨模型裂变</div>
        <div class="sc-t">CellGemma 虚拟药筛</div>
        <div class="sc-role">转化医学 × Colab</div>
        <div class="sc-desc">甲状腺癌火山图 → Colab CellGemma 虚拟扰动 → 真实 clusterProfiler + GPSAdb 对撞：证伪地塞米松、实锤曲美替尼。</div>
      </div>
      <div class="sc-metric">4 图全集仅 746 KB</div>
    </div>

    <div class="sc">
      <div>
        <div class="sc-num">场景 05 · 进化树攻坚</div>
        <div class="sc-t">林澈·H5N1 进化树重放</div>
        <div class="sc-role">病原基因组博三</div>
        <div class="sc-desc">parse=TRUE 斜体名寻址、ggnewscale 多环色阶同步、viewClade 隐藏 12/24 黄灯披露、24→28 株 MRCA 跨年无损重放。</div>
      </div>
      <div class="sc-metric">6.00 MB → 896 KB (-85%)</div>
    </div>

    <div class="sc">
      <div>
        <div class="sc-num">场景 06 · 顶刊大修战</div>
        <div class="sc-t">林博士·Cancer Cell 修回</div>
        <div class="sc-role">肿瘤多组学博四</div>
        <div class="sc-desc">横跨 8 大 R 生态：oncoPrint 132 块联动、240 基因光栅反算、护住 19 枚 KM 删失 +、接管 pheatmap、48→56 例秒级重放。</div>
      </div>
      <div class="sc-metric">17.97 MB → 2.34 MB (-87%)</div>
    </div>

    <div class="sc red">
      <div>
        <div class="sc-num">场景 07 · 红队倒逼进化</div>
        <div class="sc-t">周明远教授·毒舌体检→根治</div>
        <div class="sc-role">53 岁博导/审稿人</div>
        <div class="sc-desc">30 分钟挑出 10 项真实硬伤，直接催生最新版：审阅模式、全彩卷帘、搜索零失焦、诚实绿盾与 1.22 KB 离线回执闭环。</div>
      </div>
      <div class="sc-metric">单图 628 KB · 回执 1.22 KB</div>
    </div>
  </div>

  <div class="foot-strip">
    <div><span class="fs-k">最新版工程验证基线：</span>全栈 0 外部依赖 · 只读 .gloss/ 零写入 · 架构黑话 0 残留 · 表格连续键入 0 失焦</div>
    <div class="fs-v">pytest 26/26 PASS · glt doctor PASS · Gzip -87%</div>
  </div>
</body>
</html>"""
    _render_html_to_png(browser, html_str, out_path)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_root = Path(tempfile.mkdtemp(prefix="gloss_panoramic_vis_"))

    # Export real latest compressed offline HTMLs into tmp_root for live file:// shots
    hcc_full_html = tmp_root / "hcc_8fig_latest.gloss.html"
    hcc_single_html = tmp_root / "hcc_single_latest.gloss.html"
    export_living_unit(
        ROOT / "showcase" / "output_hcc_story" / "c1_oncoprint_landscape.gloss",
        hcc_full_html,
        project_dir=ROOT / "showcase" / "output_hcc_story",
        compress=True,
    )
    export_living_unit(
        ROOT / "showcase" / "output_hcc_story" / "c1_oncoprint_landscape.gloss",
        hcc_single_html,
        include_project_crystals=False,
        compress=True,
    )

    # Prepare an isolated copy of output_hcc_story to demonstrate real glt comment import (Act 7)
    hcc_copy = tmp_root / "hcc_import_demo"
    shutil.copytree(ROOT / "showcase" / "output_hcc_story", hcc_copy)
    zhou_receipt = {
        "schema": "gloss.comments.export/1.0",
        "exported_at": "2026-12-10T10:15:00Z",
        "reviewer": "周明远教授",
        "figures": {
            "c1_oncoprint_landscape": [
                {
                    "comment_id": "CMT-ZHOU-01",
                    "figure_id": "c1_oncoprint_landscape",
                    "status": "open",
                    "author": "周明远教授",
                    "messages": [
                        {
                            "message_id": "M1",
                            "author": "周明远教授",
                            "body": "高铁上拉完卷帘对比：色盲版 132 块复合突变和图例完全对齐，请把 HCC_P19 的 TMB 百分位和病理复核编号补进图注。",
                            "at": "2026-12-10T10:12:00Z",
                        }
                    ],
                    "anchor": {
                        "kind": "element",
                        "entities": ["HCC_P19"],
                        "view_id": "cc_double_cb",
                        "point_pt": [146.0, 92.0],
                    },
                }
            ],
            "c4_tcell_myeloid_vert": [
                {
                    "comment_id": "CMT-ZHOU-02",
                    "figure_id": "c4_tcell_myeloid_vert",
                    "status": "open",
                    "author": "周明远教授",
                    "messages": [
                        {
                            "message_id": "M1",
                            "author": "周明远教授",
                            "body": "14 寸窄屏双热图并排很清楚，请确认 FFPE_Batch 是否存在批次偏倚并补充检验统计量。",
                            "at": "2026-12-10T10:14:00Z",
                        }
                    ],
                    "anchor": {
                        "kind": "element",
                        "entities": ["SPP1", "HCC_P19"],
                        "view_id": "original",
                        "point_pt": [260.0, 175.0],
                    },
                }
            ],
        },
    }
    receipt_path = tmp_root / "prof_zhou_hsr_review.gloss-comments.json"
    receipt_path.write_text(json.dumps(zhou_receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    imp_res = import_comments(hcc_copy, receipt_path)
    reply_comment(
        hcc_copy / "c1_oncoprint_landscape.gloss",
        "CMT-ZHOU-01",
        "已核对原始台账：HCC_P19 TMB = 14.6 mut/Mb（队列第 96 百分位，47/48），病理切片号 HCC-2024-019-FFPE（RIN 7.8），已同步补入图注与修回信。",
        author="林博士 × AI Agent",
        resolve=True,
    )
    print(f"Verified comment import into isolated copy: added={imp_res['added_threads']} touched={imp_res['touched_figures']} receipt={receipt_path.stat().st_size} bytes")

    servers: list[subprocess.Popen[str]] = []
    try:
        p_natmed, url_natmed = _start_gloss_server(ROOT / "showcase" / "output_natmed")
        p_cg, url_cg = _start_gloss_server(ROOT / "showcase" / "output_cellgemma")
        p_h5n1, url_h5n1 = _start_gloss_server(ROOT / "showcase" / "output_h5n1_story")
        p_hcc, url_hcc = _start_gloss_server(ROOT / "showcase" / "output_hcc_story")
        p_hcc_imp, url_hcc_imp = _start_gloss_server(hcc_copy)
        servers.extend([p_natmed, p_cg, p_h5n1, p_hcc, p_hcc_imp])

        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME_EXEC, headless=True)

            # 0. Fig 00: Panorama Diagram
            _render_fig00_panorama(browser, ASSETS_DIR / "fig00_latest_gloss_panorama.png")
            print("Saved fig00_latest_gloss_panorama.png")

            # Helper to capture live canvas at exact 1140x822 viewport matching right pane aspect ratio
            def new_canvas_page(w: int = 1140, h: int = 822) -> tuple[Any, Page]:
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
                pg = ctx.new_page()
                return ctx, pg

            def focus_fig(pg: Page, fid: str) -> None:
                pg.evaluate(
                    "(fid) => { const el = document.querySelector('[data-obj-fig=\"' + fid + '\"]'); if (el) el.click(); }",
                    fid,
                )
                pg.wait_for_timeout(450)

            # 1. Act 1: NatMed (Lin Xiaoman) - Latest Review Mode + Screening Funnel + Hypoxia Divergence + Colorblind
            ctx, pg = new_canvas_page()
            pg.goto(url_natmed, wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=15000)
            pg.wait_for_timeout(700)
            focus_fig(pg, "nm2_comparecluster_gobp")
            pg.evaluate("() => { const b = document.querySelector('[data-bvid=\"colorblind-safe\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(450)
            _sdk(pg, "selectEntities", {"entities": ["VEGFA", "GO:0001666"]})
            pg.wait_for_timeout(450)
            shot1 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第一幕 · 湿实验破案与学习",
                        "top_title": "林小满：用最新版 Gloss 抓漏斗、辟谣妊娠通路、挡住缺氧误读",
                        "status_pill": "NatMed 5 图包仅 820 KB · 绘图未篡改",
                        "accent": "#0f766e",
                        "right_title": "nm2_comparecluster_gobp · 色盲友好版 + 实体直出核心指标",
                        "right_sub": "showcase/output_natmed (最新画布)",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "满",
                                "author": "林小满（神经免疫研二）",
                                "time": "Day 1 · 18:05",
                                "text": "脑肿瘤富集图里冒出一条 female pregnancy，而且胚胎和胶质瘤都亮了 response to hypoxia！顶栏还挂着筛选提示 464→20，我直接在图上插了图钉并选了 VEGFA，帮我核查底表别让我在组会上讲错！",
                            },
                            {
                                "role": "tools",
                                "calls": [
                                    "glt audit nm2_comparecluster_gobp.gloss  # 464->20 Top5 截断说明",
                                    "glt query nm2 --table raw --search GO:0001666,GO:0007565",
                                    "glt record-hypothesis HYP-SAME-HYPOXIA --status refutes",
                                ],
                            },
                            {
                                "role": "agent",
                                "time": "18:07",
                                "text": "已逐行核查不可篡改原表，替你挡下两颗雷：\n1. female pregnancy 并非污染：命中 6 基因（VEGFA/ADM/SPP1/TGFB1/MMP9/SLC2A1）属胶质瘤促血管核心基因，与胎盘卵黄囊巨噬同源（Cell Reports 2024）。\n2. 缺氧通路（GO:0001666）已证伪同源假说（REFUTES）：胚胎与胶质瘤 17 基因仅重合 1 个 SLC2A1（Jaccard = 5.9%），分子程序完全相反！",
                            },
                            {
                                "role": "note",
                                "title": "最新版画布直观变化",
                                "text": "旧版满屏黑话全部消失：顶栏清晰呈现「绘图未篡改」与版本胶囊「原图 / 色盲友好版」，点击实体立刻摊开核心业务指标与人性化跨图足迹，不再只给一枚空蓝药丸。",
                            },
                        ],
                    },
                    shot1,
                ),
                ASSETS_DIR / "fig01_act1_natmed_latest_funnel_and_hypoxia.png",
            )
            print("Saved fig01_act1_natmed_latest_funnel_and_hypoxia.png")

            # 2. Act 2: NatMed Edit Mode + Side-by-Side (cnetplot + spatial heatmap VEGFA linkage)
            ctx, pg = new_canvas_page()
            pg.goto(url_natmed, wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=15000)
            pg.wait_for_timeout(600)
            focus_fig(pg, "nm3_gbm_cnetplot")
            # Pin nm5_spatial_citeseq_heatmap side-by-side!
            pg.evaluate("() => { const p = document.querySelector('[data-pin-fig=\"nm5_spatial_citeseq_heatmap\"]'); if (p) p.click(); }")
            pg.wait_for_timeout(550)
            # Live server opens in Edit Mode by default; ensure dock is open on inspect tab showing Edit tools + VEGFA!
            pg.evaluate("() => { const d = document.getElementById('right-dock'); if (d && d.classList.contains('collapsed')) { const b = document.getElementById('btn-toggle-dock'); if (b) b.click(); } }")
            pg.wait_for_timeout(300)
            pg.locator('[data-dock-tab="inspect"]').click()
            pg.wait_for_timeout(300)
            _sdk(pg, "selectEntities", {"entities": ["VEGFA"]})
            pg.wait_for_timeout(450)
            shot2 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第二幕 · 双图联查与零鬼影精修",
                        "top_title": "林小满：切入「编辑模式」，双图联动 VEGFA 并 30 秒告别 Illustrator",
                        "status_pill": "编辑模式 · 256 层白边自动锁步 · Δ = 0.000 pt",
                        "accent": "#0369a1",
                        "right_title": "nm3 基因网络 + nm5 空间蛋白热图并排联动 VEGFA",
                        "right_sub": "编辑模式按需开启 · 数据坐标物理锁死",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "满",
                                "author": "林小满（神经免疫研二）",
                                "time": "Day 1 · 18:28",
                                "text": "我想把基因网络图和空间蛋白热图并排钉在一起验证 VEGFA，顺便把网络图里重叠的长通路名挪开——以前进 Illustrator 每个字底下都有 16 层白边鬼影，这里会吗？",
                            },
                            {
                                "role": "tools",
                                "calls": [
                                    "gloss-canvas: toggleStagePin('nm5_spatial_citeseq_heatmap')",
                                    "gloss-canvas: selectEntities(['VEGFA']) -> 跨 2 图同步亮起",
                                    "gloss-canvas: autoDeoverlapEditableLabels() -> 256 层白边零鬼影",
                                ],
                            },
                            {
                                "role": "agent",
                                "time": "18:30",
                                "text": "已在右窗并排钉好两图，并同步高亮枢纽基因 VEGFA：\n• 左侧 cnetplot：VEGFA 居中串联多条血管发育与缺氧响应通路；\n• 右侧空间蛋白热图：坏死区 +3.4、缺氧区 +2.8，胚胎对照 -0.9。\n点击顶栏切入「编辑模式」后可直接一键避让重叠、Shift 多选设基因斜体标红，底层 256 层白边自动跟随且绝不拖歪任何数据节点。",
                            },
                            {
                                "role": "note",
                                "title": "审阅 / 编辑双态分离的价值",
                                "text": "看数和审稿时默认保持干净「审阅模式」，只有作者要精修文字排版时才一键展开「编辑模式」工具栏，同时保留完整 ⌘Z 撤销与 .gloss.work/canvas_edits.json 持久化。",
                            },
                        ],
                    },
                    shot2,
                ),
                ASSETS_DIR / "fig02_act2_natmed_edit_mode_cnetplot_and_vegfa.png",
            )
            print("Saved fig02_act2_natmed_edit_mode_cnetplot_and_vegfa.png")

            # 3. Act 3: CellGemma Cross-Model Virtual Perturbation vs Wet-Lab Collisions
            ctx, pg = new_canvas_page()
            pg.goto(url_cg, wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=15000)
            pg.wait_for_timeout(650)
            # Switch to review mode, click colorblind-safe on cg1 or focus cg4 heatmap + open 验证与讨论记录 (audit subtab)
            _sdk(pg, "focusFigure", {"figure_id": "cg4_perturbation_reversal_heatmap"})
            pg.wait_for_timeout(500)
            _sdk(pg, "selectEntities", {"entities": ["HLA-A", "B2M", "IRF1"]})
            pg.wait_for_timeout(450)
            # Click audit subtab ("版本与核验") so we see the clean 验证与讨论记录 (REFUTES/SUPPORTS/UNMEASURED)
            pg.evaluate("() => { const t = document.querySelector('[data-isub=\"audit\"]'); if (t) t.click(); }")
            pg.wait_for_timeout(450)
            shot3 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第三幕 · 跨平台 AI 模型裂变与证伪",
                        "top_title": "CellGemma 虚拟药筛 × 真实 clusterProfiler × GPSAdb 湿实验对撞",
                        "status_pill": "4 图父子血缘空间仅 746 KB · 严格分层验证",
                        "accent": "#6d28d9",
                        "right_title": "cg2 虚拟药筛通路对比 + CellGemma Perturbation Studio 联探窗",
                        "right_sub": "showcase/output_cellgemma (in_silico 严格隔离)",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "博",
                                "author": "林博士（肿瘤计算博四）",
                                "time": "Day 2 · 10:15",
                                "text": "耐药甲状腺癌免疫冷肿瘤里 HLA-A/B/C 与 B2M 全线沉默。刚用 Colab MCP 跑完 CellGemma 虚拟药筛，地塞米松和曲美替尼得分都高——别轻信虚拟预测，用真实 clusterProfiler 和 GPSAdb 湿实验对撞验真！",
                            },
                            {
                                "role": "tools",
                                "calls": [
                                    "colab-mcp -> google/cellgemma-e4b (domain='in_silico_model')",
                                    "R: clusterProfiler::compareCluster + 双源 TF 裁决 (IRF1/CIITA)",
                                    "glt record-hypothesis: 地塞米松(REFUTES) / 曲美替尼(SUPPORTS)",
                                ],
                            },
                            {
                                "role": "agent",
                                "time": "10:18",
                                "text": "四重机制对撞完成，已分层记入右栏「验证与讨论记录」：\n• 证伪（REFUTES）：地塞米松虽压低炎症信号，但实测无法恢复 HLA-A/B/C 表达，属虚拟筛选伪命中；\n• 支持（SUPPORTS）：曲美替尼 + MAP2K1 敲除 + GPSAdb MEK 敲低三方一致重开 MHC-I 抗原递呈；\n• 未测边界（UNMEASURED）：流式表面蛋白与 CAR-T 杀伤尚未测定，明确标注待湿实验验证。",
                            },
                            {
                                "role": "note",
                                "title": "认识论卫生零黑话落地",
                                "text": "旧版拗口的「认识论账本 (.gloss.work)」已净化为科研人一看就懂的「验证与讨论记录」，依然死守「虚拟预测 ≠ 实测真值」的硬边界。",
                            },
                        ],
                    },
                    shot3,
                ),
                ASSETS_DIR / "fig03_act3_cellgemma_virtual_vs_wetlab.png",
            )
            print("Saved fig03_act3_cellgemma_virtual_vs_wetlab.png")

            # 4. Act 4: H5N1 (Lin Che) - Zero-Focus-Loss Multi-Char Search + Hidden built_layer* + MRCA Replay
            ctx, pg = new_canvas_page()
            pg.goto(url_h5n1, wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=15000)
            pg.wait_for_timeout(650)
            focus_fig(pg, "h1_h5n1_rect_tree")
            pg.evaluate("() => { const b = document.querySelector('[data-bvid=\"meeting_spotlight_tx18\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(450)
            pg.locator('[data-dock-tab="inspect"]').click()
            pg.wait_for_timeout(300)
            pg.locator("#dock-scroll button.chip", has_text="原始表").click()
            pg.wait_for_timeout(300)
            inp = pg.locator("#inp-tbl-q")
            inp.click()
            pg.keyboard.type("A/human/TX/18/2024", delay=12)
            pg.wait_for_timeout(300)
            active_id = pg.evaluate("() => document.activeElement ? document.activeElement.id : ''")
            assert active_id == "inp-tbl-q", f"Focus lost! active={active_id}"
            shot4 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第四幕 · 进化树查数与跨年重放",
                        "top_title": "林澈：连续搜索 WHO 毒株零失焦、屏蔽中间表噪声、MRCA 跨年重放",
                        "status_pill": "H5N1 5 图包仅 896 KB · 18 字符连续键入保焦点",
                        "accent": "#0f766e",
                        "right_title": "h1 进化树「靶标聚光灯版」+ 纯净原始表精确检索",
                        "right_sub": "built_layer* 自动折叠 · MRCA clade_sha256 重放",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "澈",
                                "author": "林澈（病原基因组博三）",
                                "time": "Day 2 · 15:40",
                                "text": "2025 年刚补测 4 株加州新毒株（24→28 株），整棵树整数 node 编号全乱了！我要凭支系锁重放单栏色盲版，顺便在右表直接搜人源耐药株 A/human/TX/18/2024 核对 PB2 和 NA-H275Y 突变。",
                            },
                            {
                                "role": "tools",
                                "calls": [
                                    "glt view replay h3_polar.gloss -> h5_polar_v2.gloss (clade_sha256)",
                                    "glt audit h4_viewclade.gloss  # 披露视口外隐藏 12/24 株野鸟",
                                    "canvas: #inp-tbl-q 局部 DOM 刷新 -> 命中 1 / 47 行 (焦点锁定)",
                                ],
                            },
                            {
                                "role": "agent",
                                "time": "15:42",
                                "text": "跨年重放与核查全部通过：\n• 24→28 株凭稳定单系签名（clade_sha256）无损继承单栏色盲配色与三套 ggnewscale 图例，外圈常量深度柱零误伤，Δ = 0.000 pt；\n• viewClade 局部放大自动亮黄灯披露被截掉的 12/24 株野鸟，正文样本量自动剔除 23 个内部节点核准 n = 24；\n• 右侧原始表已自动折叠 6 张 built_layer* 内部表，连续输入 18 字符丝滑定位 Human / PB2-K / H275Y。",
                            },
                            {
                                "role": "note",
                                "title": "P0 搜索失焦 Bug 彻底根治",
                                "text": "旧版每敲 1 个字母就整栏 innerHTML 重绘踢掉光标，且满屏 built_layer1..6；新版仅局部刷新表体 tbody，WHO 斜杠毒株名一口气敲完即点即亮。",
                            },
                        ],
                    },
                    shot4,
                ),
                ASSETS_DIR / "fig04_act4_h5n1_clean_search_and_mrca.png",
            )
            print("Saved fig04_act4_h5n1_clean_search_and_mrca.png")

            # 5. Act 5: HCC (Dr. Lin) - Full-Color Curtain Diff + Entity Values + Humanized Cross-Figure Footprints
            ctx, pg = new_canvas_page()
            pg.goto(url_hcc, wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=15000)
            pg.wait_for_timeout(650)
            focus_fig(pg, "c1_oncoprint_landscape")
            pg.evaluate("() => { const b = document.querySelector('[data-bvid=\"cc_double_cb\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(450)
            pg.evaluate("() => { const c = document.querySelector('[data-bcurtain=\"1\"]'); if (c) c.click(); }")
            pg.wait_for_timeout(400)
            pg.locator('[data-dock-tab="inspect"]').click()
            pg.wait_for_timeout(250)
            _sdk(pg, "selectEntities", {"entities": ["HCC_P19"]})
            pg.wait_for_timeout(450)
            shot5 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第五幕 · 肿瘤多组学全彩卷帘改版",
                        "top_title": "林博士：132 块 oncoPrint 一键色盲改版 + 卷帘比对 + 跨 7 图证据穿透",
                        "status_pill": "HCC 8 图包 17.97 MB → 2.34 MB · Δ = 0.000 pt",
                        "accent": "#1d4ed8",
                        "right_title": "c1_oncoprint 全彩「⇆ 对比原图」卷帘 + HCC_P19 真值与跨图足迹",
                        "right_sub": "showcase/output_hcc_story (审阅模式)",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "博",
                                "author": "林博士（肿瘤计算博四）",
                                "time": "Day 2 · 21:10",
                                "text": "Cancer Cell 审稿人要求全套 8 生态图表转双栏色盲友好、锁死高 TMB 却耐药的异常患者 HCC_P19，并在截稿前补入 8 例新验证患者（48→56 例）。帮我一键改版并用卷帘把关图例对齐！",
                            },
                            {
                                "role": "tools",
                                "calls": [
                                    "glt view apply c1_oncoprint -> cc_double_cb (132 复合块联动)",
                                    "glt audit c3_ggbreak & c6_km -> 揪出吞点 HCC_P37 · 护住 19 枚删失 +",
                                    "glt view replay c2_bulk240 -> v2 (48->56 例列序洗牌秒级重放)",
                                ],
                            },
                            {
                                "role": "agent",
                                "time": "21:13",
                                "text": "全套修回与核验已就绪：\n• 右图开启「⇆ 对比原图」卷帘：左半原图红绿 vs 右半 Okabe-Ito 蓝橙全彩无压暗比对，图例—色块 100% 原子双射；\n• 点选 HCC_P19，右栏直接列出「顶部临床注释（TMB 14.6 / NonResponder）」与「主矩阵（TP53 Missense / ARID1A Truncating / TERT Missense）」；\n• 底部 8 图跨生态证据网（含 240 基因光栅热图、合作者 pheatmap、circlize 弦图与 v2 扩充队）一键并排互证。",
                            },
                            {
                                "role": "note",
                                "title": "告别三级深埋菜单与晦涩内部 ID",
                                "text": "版本切换与卷帘对比直接升级为图框顶栏一等按钮；右栏跨图足迹直接展示「图1 · Stacked T-Cell...」人性化图名，不再暴露 c4_tcell_myeloid_vert 内部代号。",
                            },
                        ],
                    },
                    shot5,
                ),
                ASSETS_DIR / "fig05_act5_hcc_curtain_and_entity_values.png",
            )
            print("Saved fig05_act5_hcc_curtain_and_entity_values.png")

            # 6. Act 6: Prof. Zhou Offline HSR 14" Laptop Review (file://) - Auto-Yield Split + Humble Shield
            # Capture offline file:// humble shield over curtain diff on 1120x840
            ctx, pg = new_canvas_page()
            pg.goto(hcc_full_html.as_uri(), wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=20000)
            pg.wait_for_timeout(800)
            # Notice offline file:// automatically opens in Review Mode!
            pg.evaluate("() => { const b = document.querySelector('[data-bvid=\"cc_double_cb\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(450)
            pg.evaluate("() => { const c = document.querySelector('[data-bcurtain=\"1\"]'); if (c) c.click(); }")
            pg.wait_for_timeout(350)
            pg.locator("#btn-trust-modal").click()
            pg.wait_for_timeout(400)
            shot6 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第六幕 · 挑剔博导高铁离线终审",
                        "top_title": "周明远教授：断网打开 2.34 MB 活图，审阅「绘图未篡改」诚实边界",
                        "status_pill": "纯离线 file:// · 默认审阅模式 · 零装 R / 零开聊天框",
                        "accent": "#b45309",
                        "left_badge": "周教授高铁实景 · 断网独立审稿",
                        "left_sub": "MacBook 14\" · 零 Agent 依赖",
                        "right_title": "纯离线 file:// 打开 hcc_8fig_latest.gloss.html (2.34 MB)",
                        "right_sub": "单图轻量版仅 628 KB · 微信秒传",
                        "input_hint": "纯离线审稿场景：导师无需 AI 聊天框，直接在右侧画布独立核查与插图钉",
                        "input_btn": "离线独立审阅",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "周",
                                "author": "周明远教授（53 岁博导 · 高铁断网）",
                                "time": "Day 3 · 09:40",
                                "text": "上次我把旧版 Gloss 骂了三十分钟：18 MB 微信都发不出去、满屏看不懂的架构黑话、还敢亮个「全部通过」绿盾牌替科学背书。今天小满和林博士发来最新版，单图只有 628 KB、8 图全集才 2.34 MB，我倒要看看改了多少！",
                            },
                            {
                                "role": "tools",
                                "header": "OFFLINE BROWSER RUNTIME (ZERO BACKEND · ZERO NETWORK)",
                                "calls": [
                                    "DecompressionStream('gzip') -> 8 晶核 180ms 毫秒解压就绪",
                                    "default uiMode = 'review' (隐藏首屏矢量修图与内部 JSON 路径)",
                                    "window.innerWidth < 1220 并排双图 -> 自动收起边栏反邮票化",
                                ],
                            },
                            {
                                "role": "agent",
                                "badge": "实",
                                "author": "周教授的 3 项当场体检记录",
                                "time": "09:52",
                                "text": "1. 开箱清爽：离线默认就是「审阅模式」，没一堆修图按钮糊脸，拉一拉卷帘就能核对色盲版；\n2. 窄屏能看：在 14 寸屏并排比对 T 细胞双热图和陈师姐 pheatmap 时，边栏自动收起，终于不是两枚邮票了；\n3. 边界诚实：点开绿标，它不再吹嘘「科学全部通过」，而是白纸黑字写明——仅证明绘图几何与文件未被篡改，实验设计与统计仍须审稿人把关。这点像做科研的！",
                            },
                            {
                                "role": "note",
                                "title": "从红队批评到导师点头认可",
                                "text": "把 53 岁不写代码的博导与顶刊审稿人真正当作一等公民用户设计，才让活图从「极客玩具」进化成课题组和期刊都愿意用的科学载体。",
                            },
                        ],
                    },
                    shot6,
                ),
                ASSETS_DIR / "fig06_act6_prof_zhou_offline_hsr_review.png",
            )
            print("Saved fig06_act6_prof_zhou_offline_hsr_review.png")

            # 7. Act 7: 1.22 KB Offline Receipt -> glt comment import -> Resolved Full Loop!
            ctx, pg = new_canvas_page()
            pg.goto(url_hcc_imp, wait_until="domcontentloaded")
            pg.wait_for_selector("svg", timeout=15000)
            pg.wait_for_timeout(650)
            focus_fig(pg, "c1_oncoprint_landscape")
            pg.evaluate("() => { const b = document.querySelector('[data-bvid=\"cc_double_cb\"]'); if (b) b.click(); }")
            pg.wait_for_timeout(400)
            # Switch right dock to 批注 (comments) tab so Prof. Zhou's imported comment + reply + export receipt button are crystal clear!
            pg.locator('[data-dock-tab="comments"]').click()
            pg.wait_for_timeout(450)
            shot7 = pg.screenshot()
            ctx.close()
            _render_html_to_png(
                browser,
                _compose_dual_window_html(
                    {
                        "step_pill": "第七幕 · 1.22 KB 离线回执终审闭环",
                        "top_title": "周教授发回 1.22 KB 批注回执 → 学生一键合入 → 正式交付修回活图",
                        "status_pill": "只读 .gloss/ 零改动 · 回执幂等合入 · 全课题闭环",
                        "accent": "#047857",
                        "right_title": "批注栏实时合入「周明远教授」2 条离线批注并逐项核验关闭",
                        "right_sub": "glt comment import · .gloss.work/comments.json",
                        "messages": [
                            {
                                "role": "user",
                                "badge": "周",
                                "author": "周明远教授（微信发回 1.22 KB 小文件）",
                                "time": "Day 3 · 10:16",
                                "text": "我在高铁上直接点「导出批注回执 (.json)」给你们发回去了，才 1.22 KB 不用传大文件。两条意见都钉在原图坐标上，补完图注和批次检验就按这版提交 Cancer Cell 修回！",
                            },
                            {
                                "role": "tools",
                                "calls": [
                                    "glt comment import showcase/hcc prof_zhou_hsr_review.gloss-comments.json",
                                    "-> imported=2 (CMT-ZHOU-01, CMT-ZHOU-02) · .gloss/ SHA-256 零变动",
                                    "glt comment reply CMT-ZHOU-01 --resolve (附 TMB 第 96 百分位与病理号)",
                                    "glt export-living --compress -> 最终交付活图 2.34 MB (单图 628 KB)",
                                ],
                            },
                            {
                                "role": "agent",
                                "time": "10:19",
                                "text": "已自动合入周教授的 2 条离线批注并完成逐条闭环：\n• CMT-ZHOU-01（c1_oncoprint）：已核对原始台账补齐 HCC_P19 TMB = 14.6（队列 47/48，第 96 百分位）与病理切片号 HCC-2024-019-FFPE，图钉已翻绿解决；\n• CMT-ZHOU-02（c4 双热图）：FFPE_Batch 批次效应检验结果已回填至图注与修回信。\n所有讨论均落在旁侧 .gloss.work/，底层只读源图通过全量 SHA-256 校验。",
                            },
                            {
                                "role": "note",
                                "title": "完整科研认知飞轮彻底合拢",
                                "text": "研二新手学习破案 × 博士生多生态攻坚 × 跨模型虚拟筛选证伪 × 挑剔博导离线终审与 1.22 KB 回执合入——全角色共享同一套只读硬事实与轻盈活出口。",
                            },
                        ],
                    },
                    shot7,
                ),
                ASSETS_DIR / "fig07_act7_receipt_import_and_full_loop.png",
            )
            print("Saved fig07_act7_receipt_import_and_full_loop.png")

            browser.close()
    finally:
        for p in servers:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
        shutil.rmtree(tmp_root, ignore_errors=True)

    print("ALL 8 LATEST-GLOSS PANORAMIC VISUALS RENDERED SUCCESSFULLY!")


if __name__ == "__main__":
    main()
