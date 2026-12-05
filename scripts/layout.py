"""几何布局：泳道、节点、连线的坐标计算（matplotlib 渲染与 drawio 导出共用同一套坐标）。"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "spec"

# 画布单位：1 单位 ≈ 0.00862 英寸（32 英寸画幅下的设计像素）
MARGIN_L = 60
MARGIN_R = 60
LANE_LABEL_W = 200
COL_PITCH = 126
NODE_W = 114
NODE_H = 64
LANE_H = 148
LANE_TOP = 170
PHASE_TOP = 132
TITLE_H = 132
COLS = 27

W_LANES = COL_PITCH * COLS
LANE_X0 = MARGIN_L
LANE_X1 = LANE_X0 + LANE_LABEL_W + W_LANES
CANVAS_W = LANE_X1 + MARGIN_R
CANVAS_H = LANE_TOP + LANE_H * 8 + 168

PHASES = [
    {"name": "阶段一 · 受理与资格审核", "c0": 1, "c1": 7},
    {"name": "阶段二 · 方案 · 报价 · 签约", "c0": 8, "c1": 12},
    {"name": "阶段三 · 收款与账号开通", "c0": 13, "c1": 18},
    {"name": "阶段四 · 入驻与首次回访", "c0": 19, "c1": 27},
]


def load_model():
    model = json.loads((SPEC / "process-model.json").read_text(encoding="utf-8"))
    catalog = json.loads((SPEC / "step-catalog.json").read_text(encoding="utf-8"))
    return model, catalog


def lane_index(model):
    return {lane["id"]: i for i, lane in enumerate(model["lanes"])}


def lane_rect(i, model):
    y = LANE_TOP + i * LANE_H
    return (LANE_X0, y, LANE_X1 - LANE_X0, LANE_H)


def col_center(col):
    return LANE_X0 + LANE_LABEL_W + (col - 0.5) * COL_PITCH


def node_rect(node, model):
    idx = lane_index(model)[node["lane"]]
    _, y, _, h = lane_rect(idx, model)
    cx = col_center(node["col"])
    cy = y + h / 2.0
    if node["type"] == "gateway":
        hw, hh = 56, 33
    elif node["type"] in ("start", "end"):
        hw, hh = 62, 34
    else:
        hw, hh = NODE_W / 2.0, NODE_H / 2.0
    return {"cx": cx, "cy": cy, "x0": cx - hw, "y0": cy - hh, "x1": cx + hw, "y1": cy + hh,
            "hw": hw, "hh": hh, "lane": idx}


def geometry(model):
    return {n["id"]: node_rect(n, model) for n in model["nodes"]}


def route_points(route, s, t):
    """返回折线顶点（含起终点），端点贴住节点边框。"""
    sy, ty = s["cy"], t["cy"]
    if route == "h":
        return [(s["x1"], sy), (t["x0"] - 2, sy)]
    if route == "raise":
        ch = (s["x1"] + t["x0"]) / 2.0
        return [(s["x1"], sy), (ch, sy), (ch, ty), (t["x0"] - 2, ty)]
    if route == "drop":
        ch = s["cx"]
        return [(ch, s["y1"]), (ch, ty), (t["x0"] - 2, ty)]
    if route == "corner_ld":
        return [(s["x0"], sy - 16), (t["cx"], sy - 16), (t["cx"], t["y0"] - 2)]
    if route == "corner_ul":
        return [(s["cx"], s["y0"]), (s["cx"], ty), (t["x1"], ty)]
    if route == "loop":
        ly = s["y0"] - 22
        return [(s["cx"], s["y0"]), (s["cx"], ly), (t["cx"], ly), (t["cx"], t["y0"] - 2)]
    raise ValueError(f"unknown route: {route}")


def polyline_length(pts):
    return sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(pts, pts[1:]))


def point_at(pts, frac):
    total = polyline_length(pts)
    target = total * frac
    walked = 0.0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        seg = math.hypot(x2 - x1, y2 - y1)
        if walked + seg >= target and seg > 0:
            k = (target - walked) / seg
            return (x1 + (x2 - x1) * k, y1 + (y2 - y1) * k)
        walked += seg
    return pts[-1]


def char_width(ch):
    """版面上按字宽估算：中文 1.0，ASCII 约 0.55。"""
    return 0.55 if ord(ch) < 128 else 1.0


def wrap_label(text, max_chars=9.0):
    """按字宽折行，返回行列表。"""
    out = []
    for raw in text.split("\n"):
        line, width = "", 0.0
        for ch in raw:
            w = char_width(ch)
            if width + w > max_chars and line:
                out.append(line)
                line, width = ch, w
            else:
                line += ch
                width += w
        out.append(line)
    return out
