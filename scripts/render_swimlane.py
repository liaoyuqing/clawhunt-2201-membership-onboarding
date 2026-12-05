"""渲染泳道图：PNG + PDF（matplotlib 产线，与 drawio 源文件同源同坐标）。"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

import layout as L

CN_FONT = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "Source Han Sans SC"]
matplotlib.rcParams["font.sans-serif"] = CN_FONT
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["axes.unicode_minus"] = False

INK = "#22303C"
MUTED = "#5B6B7C"
LANE_LINE = "#C7D2DF"
LANE_HDR = "#EDF2F8"
EDGE = "#56687C"
TASK_FILL, TASK_EDGE = "#EAF2FB", "#3C6E9F"
SUB_FILL, SUB_EDGE = "#F3ECFA", "#6C4A9C"
GW_FILL, GW_EDGE = "#FFF7DF", "#B8860B"
START_FILL, START_EDGE = "#E4F3E8", "#2F7D4F"
END_FILL, END_EDGE = "#FBEBE9", "#A93A2E"
PHASE_FILL = ["#EEF4FA", "#F3EFF9", "#EFF6F1", "#FBF3EC"]

LANE_ACCENT = {
    "MEMBER": "#2F6FA8", "BD": "#C07A1E", "AM": "#2E7D6B", "MGMT": "#6B4FA0",
    "FIN": "#2F7D4F", "FRONT": "#1F7A8C", "OPS": "#A04B7A", "PLATFORM": "#4A5568",
}

PT_PER_UNIT = 0.6206
FS_TASK = 6.3
FS_SUB_HEAD = 6.0
FS_SUB_BODY = 6.2
FS_GW = 5.8
FS_LANE = 9.4
FS_ROLE = 5.2
FS_EDGE = 5.6
LH = 11.4


def text_w(s, fs):
    return sum(L.char_width(c) for c in s) * fs / PT_PER_UNIT


def stadium(ax, r, fill, edge, lw=1.4, rounding=24):
    ax.add_patch(FancyBboxPatch((r["x0"], r["y0"]), r["x1"] - r["x0"], r["y1"] - r["y0"],
                                boxstyle=f"round,pad=0,rounding_size={rounding}",
                                linewidth=lw, edgecolor=edge, facecolor=fill, zorder=4))


def task_box(ax, r):
    ax.add_patch(FancyBboxPatch((r["x0"], r["y0"]), r["x1"] - r["x0"], r["y1"] - r["y0"],
                                boxstyle="round,pad=0,rounding_size=7",
                                linewidth=1.0, edgecolor=TASK_EDGE, facecolor=TASK_FILL, zorder=4))


def subprocess_box(ax, r):
    task_box(ax, r)
    ax.patches[-1].set_facecolor(SUB_FILL)
    ax.patches[-1].set_edgecolor(SUB_EDGE)
    m = 5.0
    ax.add_patch(Rectangle((r["x0"] + m, r["y0"] + m), r["x1"] - r["x0"] - 2 * m,
                           r["y1"] - r["y0"] - 2 * m, fill=False, linewidth=0.7,
                           edgecolor=SUB_EDGE, zorder=5))


def gateway_shape(ax, r):
    ax.add_patch(Polygon([(r["cx"], r["y0"]), (r["x1"], r["cy"]), (r["cx"], r["y1"]),
                          (r["x0"], r["cy"])], closed=True, linewidth=1.05,
                         edgecolor=GW_EDGE, facecolor=GW_FILL, zorder=4))


def arrow(ax, pts, dashed=False):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], color=EDGE, linewidth=0.9, zorder=3,
            solid_capstyle="butt", linestyle=(0, (4, 2.4)) if dashed else "-")
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    ang = math.atan2(y2 - y1, x2 - x1)
    ln, hw = 6.8, 2.9
    bx, by = x2 - ln * math.cos(ang), y2 - ln * math.sin(ang)
    px, py = -math.sin(ang) * hw, math.cos(ang) * hw
    ax.add_patch(Polygon([(x2, y2), (bx + px, by + py), (bx - px, by - py)], closed=True,
                         facecolor=EDGE, edgecolor=EDGE, linewidth=0, zorder=3))


def draw_block(ax, cx, cy, lines, fs, lh=LH, bold_upto=0, color=INK):
    top = cy - (len(lines) - 1) * lh / 2.0
    for i, line in enumerate(lines):
        ax.text(cx, top + i * lh, line, ha="center", va="center", fontsize=fs, color=color,
                fontweight="bold" if i < bold_upto else "normal", zorder=6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--out-dir", default=str(L.ROOT / "diagrams"))
    args = ap.parse_args()

    model, catalog = L.load_model()
    geo = L.geometry(model)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 版面单位换算：整幅画按 32 英寸设计，保证字体与图幅比例稳定
    scale = 32.0 / L.CANVAS_W
    global PT_PER_UNIT
    PT_PER_UNIT = 72.0 * scale

    fig = plt.figure(figsize=(L.CANVAS_W * scale, L.CANVAS_H * scale), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, L.CANVAS_W)
    ax.set_ylim(L.CANVAS_H, 0)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    x0, x1 = L.LANE_X0, L.LANE_X1
    ax.text(x0, 42, model["meta"]["title"], fontsize=20, fontweight="bold", color="#16324F",
            va="center", ha="left")
    ax.text(x0, 76, model["meta"]["subtitle"], fontsize=10, color=MUTED, va="center", ha="left")
    meta = ("8 条岗位泳道 · 24 个步骤 · 3 个排他网关 · 3 处子流程引用 · "
            "起点：潜在会员确认入会意向 · 终点：会员经理完成入驻后首次回访")
    ax.text(x0, 100, meta, fontsize=7.2, color=MUTED, va="center", ha="left")
    ax.text(x1, 42, "S1-BP-003 · v1.0", fontsize=9, color="#16324F", va="center",
            ha="right", fontweight="bold")

    # 阶段带
    for i, ph in enumerate(L.PHASES):
        px0 = L.col_center(ph["c0"]) - 58
        px1 = L.col_center(ph["c1"]) + 58
        ax.add_patch(FancyBboxPatch((px0, 128), px1 - px0, 30, boxstyle="round,pad=0,rounding_size=6",
                                    facecolor=PHASE_FILL[i % 4], edgecolor="none", zorder=1))
        ax.text((px0 + px1) / 2, 143, ph["name"], fontsize=6.6, color="#44576B",
                fontweight="bold", ha="center", va="center", zorder=2)

    # 泳道
    for i, lane in enumerate(model["lanes"]):
        x, y, w, h = L.lane_rect(i, model)
        ax.add_patch(Rectangle((x, y), w, h, facecolor="#FFFFFF" if i % 2 == 0 else "#F8FAFC",
                               edgecolor=LANE_LINE, linewidth=0.7, zorder=1))
        ax.add_patch(Rectangle((x, y), L.LANE_LABEL_W, h, facecolor=LANE_HDR,
                               edgecolor=LANE_LINE, linewidth=0.7, zorder=2))
        ax.add_patch(Rectangle((x, y), 5, h, facecolor=LANE_ACCENT[lane["id"]],
                               edgecolor="none", zorder=3))
        ax.text(x + 17, y + h / 2 - 15, lane["name"], fontsize=FS_LANE, fontweight="bold",
                color="#16324F", va="center", ha="left", zorder=3)
        role = L.wrap_label(lane["role"], 20.0)
        ax.text(x + 17, y + h / 2 + 3, "\n".join(role), fontsize=FS_ROLE, color=MUTED,
                va="top", ha="left", zorder=3, linespacing=1.42)
        ax.text(x + L.LANE_LABEL_W - 9, y + 9, f"L{i + 1}", fontsize=5.0, color="#8A98A8",
                va="top", ha="right", zorder=3)

    # 连线
    for e in model["edges"]:
        s, t = geo[e["from"]], geo[e["to"]]
        pts = L.route_points(e["route"], s, t)
        arrow(ax, pts, dashed=e["route"] in ("corner_ld", "corner_ul", "loop"))
        if e.get("label"):
            bx, by = L.point_at(pts, 0.42)
            ax.text(bx + e.get("ldx", 0), by + e.get("ldy", 0), e["label"], fontsize=FS_EDGE,
                    color="#3E4C5A", ha="center", va="center", zorder=7,
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.92))

    # 节点
    for n in model["nodes"]:
        r = geo[n["id"]]
        t = n["type"]
        if t in ("start", "end"):
            fill, edge = (START_FILL, START_EDGE) if t == "start" else (END_FILL, END_EDGE)
            stadium(ax, r, fill, edge)
            if t == "end":
                stadium(ax, {"x0": r["x0"] + 2.8, "y0": r["y0"] + 2.8, "x1": r["x1"] - 2.8,
                             "y1": r["y1"] - 2.8}, "none", END_EDGE, lw=0.7, rounding=21)
            draw_block(ax, r["cx"], r["cy"], L.wrap_label(n["label"], 7.0), 5.9, lh=9.0)
        elif t == "gateway":
            gateway_shape(ax, r)
            ax.text(r["cx"], r["cy"], "X", fontsize=9.4, fontweight="bold", color="#8A6410",
                    ha="center", va="center", zorder=6)
            ax.text(r["cx"], r["y0"] - 6, "\n".join(L.wrap_label(n["name"], 8.2)),
                    fontsize=FS_GW, color="#8A6410", fontweight="bold", ha="center", va="bottom",
                    zorder=6, linespacing=1.3,
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.88))
        elif t == "subprocess":
            subprocess_box(ax, r)
            head, body = n["label"].split("\n", 1)
            head_lines = L.wrap_label(head, 10.6)
            body_lines = L.wrap_label(body, 9.5)
            lines = head_lines + body_lines
            total = len(lines)
            top = r["cy"] - (total - 1) * LH / 2.0
            for i, line in enumerate(lines):
                fs = FS_SUB_HEAD if i < len(head_lines) else FS_SUB_BODY
                ax.text(r["cx"], top + i * LH, line, ha="center", va="center", fontsize=fs,
                        color="#3B2A57", fontweight="bold" if i < len(head_lines) else "normal",
                        zorder=6)
            ax.add_patch(Rectangle((r["x1"] - 35, r["y1"] - 13), 28, 9.4, facecolor=SUB_EDGE,
                                   edgecolor="none", zorder=6))
            ax.text(r["x1"] - 21, r["y1"] - 8.3, n["sub"]["code"], fontsize=4.5, color="white",
                    ha="center", va="center", zorder=7)
        else:
            task_box(ax, r)
            draw_block(ax, r["cx"], r["cy"], L.wrap_label(n["label"], 9.5), FS_TASK)

    # 图例
    ly = L.LANE_TOP + L.LANE_H * 8 + 40
    ax.text(L.LANE_X0, ly, "图例", fontsize=7.6, fontweight="bold", color="#16324F", va="center")
    cx = L.LANE_X0 + 44
    fs_leg = 6.4
    for kind, label in [("event", "开始 / 结束事件"), ("task", "任务步骤"),
                        ("gw", "排他网关（X 标记）"), ("sub", "子流程引用（双边框）"),
                        ("dash", "回流 / 补正"), ("flow", "流程方向")]:
        if kind == "event":
            ax.add_patch(FancyBboxPatch((cx, ly - 6.5), 30, 13, boxstyle="round,pad=0,rounding_size=6.5",
                                        facecolor=START_FILL, edgecolor=START_EDGE, linewidth=1.1))
            ax.add_patch(FancyBboxPatch((cx + 1.6, ly - 4.9), 26.8, 9.8,
                                        boxstyle="round,pad=0,rounding_size=4.9",
                                        facecolor="none", edgecolor=END_EDGE, linewidth=0.6))
            cx += 37
        elif kind == "task":
            ax.add_patch(FancyBboxPatch((cx, ly - 6.5), 30, 13, boxstyle="round,pad=0,rounding_size=3",
                                        facecolor=TASK_FILL, edgecolor=TASK_EDGE, linewidth=1.0))
            cx += 37
        elif kind == "gw":
            ax.add_patch(Polygon([(cx + 14, ly - 7.5), (cx + 28, ly), (cx + 14, ly + 7.5), (cx, ly)],
                                 closed=True, facecolor=GW_FILL, edgecolor=GW_EDGE, linewidth=1.0))
            ax.text(cx + 14, ly, "X", fontsize=6.2, fontweight="bold", color="#8A6410",
                    ha="center", va="center")
            cx += 35
        elif kind == "sub":
            ax.add_patch(Rectangle((cx, ly - 6.5), 30, 13, facecolor=SUB_FILL, edgecolor=SUB_EDGE,
                                   linewidth=1.0))
            ax.add_patch(Rectangle((cx + 2.6, ly - 4.1), 24.8, 8.2, fill=False, edgecolor=SUB_EDGE,
                                   linewidth=0.7))
            cx += 37
        elif kind == "dash":
            ax.plot([cx, cx + 28], [ly, ly], color=EDGE, linewidth=0.9, linestyle=(0, (4, 2.4)))
            cx += 35
        else:
            ax.annotate("", xy=(cx + 28, ly), xytext=(cx, ly),
                        arrowprops=dict(arrowstyle="-|>", color=EDGE, linewidth=0.9))
            cx += 35
        ax.text(cx, ly, label, fontsize=fs_leg, color=INK, va="center", ha="left")
        cx += text_w(label, fs_leg) + 26

    # 页脚
    fy = L.CANVAS_H - 34
    ax.plot([L.LANE_X0, L.LANE_X1], [fy - 20, fy - 20], color=LANE_LINE, linewidth=0.7)
    ax.text(L.LANE_X0, fy, "数据均为虚构样例，不含任何真实企业或个人信息 · 与 spec/process-model.json 同源生成 · "
                           "PNG 200 dpi / PDF 矢量 · 生成脚本 scripts/render_swimlane.py",
            fontsize=6.0, color=MUTED, va="center", ha="left")
    ax.text(L.LANE_X1, fy, "会员空间平台 · 业务蓝图与流程图 · S1-BP-003", fontsize=6.0,
            color=MUTED, va="center", ha="right")

    png = out / "membership-onboarding-swimlane.png"
    pdf = out / "membership-onboarding-swimlane.pdf"
    fig.savefig(png, dpi=args.dpi, facecolor="white")
    fig.savefig(pdf, facecolor="white")
    plt.close(fig)
    from PIL import Image
    im = Image.open(png)
    print(f"PNG {png.name} {im.size[0]}x{im.size[1]} {png.stat().st_size / 1024:.0f} KB")
    print(f"PDF {pdf.name} {pdf.stat().st_size / 1024:.0f} KB")
    print(f"canvas {L.CANVAS_W}x{L.CANVAS_H} units, lanes={len(model['lanes'])} "
          f"nodes={len(model['nodes'])} edges={len(model['edges'])}")


if __name__ == "__main__":
    main()
