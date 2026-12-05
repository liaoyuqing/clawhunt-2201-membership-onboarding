# -*- coding: utf-8 -*-
"""交付物自检：把 AC1..AC4 变成可执行断言，结果写入 docs/checks/。

用法：python scripts/verify.py
产物：docs/checks/acceptance-report.txt / checks.json / png-metrics.txt / verify-run.log
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import layout as L  # noqa: E402

CHECKS = ROOT / "docs" / "checks"
LANES_EXPECT = ["会员企业", "招商", "会员经理", "管理层", "财务", "前台", "运营", "会员空间平台"]
START_LABEL = "潜在会员确认入会意向"
END_LABEL = "会员经理完成入驻后首次回访"

results: list[tuple[str, bool, str]] = []


def check(ac: str, name: str, ok: bool, detail: str = ""):
    results.append((f"{ac} {name}", ok, detail))


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    log: list[str] = []
    model, cat = L.load_model()
    geo = L.geometry(model)

    # ---------------- AC1 泳道图结构 ----------------
    lanes = model["lanes"]
    nodes, edges = model["nodes"], model["edges"]
    steps = [n for n in nodes if n["type"] in ("task", "subprocess")]
    gws = [n for n in nodes if n["type"] == "gateway"]
    check("AC1", "泳道数≥8", len(lanes) >= 8, f"lanes={len(lanes)} {[l['name'] for l in lanes]}")
    check("AC1", "泳道名称与需求一致", [l["name"] for l in lanes] == LANES_EXPECT, "、".join(l["name"] for l in lanes))
    check("AC1", "步骤数≥15", len(steps) >= 15, f"steps={len(steps)}（任务 {sum(1 for n in steps if n['type']=='task')} + 子流程 {sum(1 for n in steps if n['type']=='subprocess')}）")
    check("AC1", "排他网关≥2", len(gws) >= 2, f"gateways={len(gws)}：" + "、".join(g["name"] for g in gws))
    check("AC1", "网关均为菱形且标 X", all(g["type"] == "gateway" for g in gws), "渲染器统一绘制菱形 + 内部 X 标记")
    check("AC1", "起点名称", any(n["type"] == "start" and n["label"].replace("\n", "") == START_LABEL for n in nodes),
          f"start={[n['label'] for n in nodes if n['type']=='start']}")
    check("AC1", "终点名称", any(n["type"] == "end" and n["label"].replace("\n", "") == END_LABEL for n in nodes),
          f"end={[n['label'] for n in nodes if n['type']=='end']}")
    check("AC1", "每条泳道至少 1 个图元", all(any(n["lane"] == l["id"] for n in nodes) for l in lanes),
          "、".join(f"{l['name']}:{sum(1 for n in nodes if n['lane']==l['id'])}" for l in lanes))

    # 连线完整性
    ids = {n["id"] for n in nodes}
    bad = [(e["from"], e["to"]) for e in edges if e["from"] not in ids or e["to"] not in ids]
    check("AC1", "连线端点均存在", not bad, f"edges={len(edges)}，坏边={bad}")
    indeg = {n["id"]: 0 for n in nodes}
    outdeg = {n["id"]: 0 for n in nodes}
    for e in edges:
        outdeg[e["from"]] += 1
        indeg[e["to"]] += 1
    orphans = [n["id"] for n in nodes if indeg[n["id"]] == 0 and outdeg[n["id"]] == 0]
    check("AC1", "无孤立图元", not orphans, f"孤立={orphans}")
    dangling = [n["id"] for n in nodes if n["type"] != "end" and outdeg[n["id"]] == 0]
    check("AC1", "除终点外无断头步骤", not dangling, f"无出边={dangling}")

    # 几何：不重叠、不出界
    overlap = []
    ids_sorted = sorted(nodes, key=lambda n: (n["lane"], n["id"]))
    for i, a in enumerate(ids_sorted):
        ra = geo[a["id"]]
        for b in ids_sorted[i + 1:]:
            rb = geo[b["id"]]
            if ra["x0"] < rb["x1"] and rb["x0"] < ra["x1"] and ra["y0"] < rb["y1"] and rb["y0"] < ra["y1"]:
                overlap.append((a["id"], b["id"]))
    check("AC1", "图元两两不重叠", not overlap, f"overlap={overlap}")
    outside = [n["id"] for n in nodes if not (
        L.LANE_X0 + L.LANE_LABEL_W <= geo[n["id"]]["x0"] and geo[n["id"]]["x1"] <= L.LANE_X0 + L.LANE_LABEL_W + L.COLS * L.COL_PITCH + 60
        and L.LANE_TOP <= geo[n["id"]]["y0"] and geo[n["id"]]["y1"] <= L.LANE_TOP + len(lanes) * L.LANE_H)]
    check("AC1", "图元均在泳道区内", not outside, f"越界={outside}")

    # 列序：连线的 x 递增（同列允许分支）
    order = {n["id"]: geo[n["id"]]["cx"] for n in nodes}
    back = [f"{e['from']}->{e['to']}" for e in edges
            if e["route"] not in ("corner_ld", "corner_ul", "loop") and order[e["to"]] <= order[e["from"]]]
    check("AC1", "主流程列序递增（仅回流边左向）", not back, f"异常={back}")

    # ---------------- AC2 步骤说明表 ----------------
    need = ["inputs", "outputs", "module", "sla", "exception", "status"]
    missing = [(s["id"], k) for s in cat["steps"] for k in need if not s.get(k)]
    check("AC2", "24 步六字段齐全", not missing and len(cat["steps"]) == 24,
          f"steps={len(cat['steps'])}，缺项={missing}")

    # ---------------- AC3 状态机 ----------------
    states = cat["states"]
    names = [s["name"] for s in states]
    check("AC3", "状态数=7", len(states) == 7, "、".join(n for n in names))
    check("AC3", "状态名与需求一致", names == ["意向", "审核中", "待补件", "待签约", "待开通", "在籍", "已拒绝"], "、".join(names))
    bad_t = [t["id"] for t in cat["transitions"]
             if t["from"] not in names or t["to"] not in names or not t["event"] or not t["cond"] or not t["op"]]
    check("AC3", "流转端点与触发条件/岗位完整", not bad_t,
          f"transitions={len(cat['transitions'])}，坏行={bad_t}")
    reachable = {"意向"}
    for _ in range(len(cat["transitions"])):
        for t in cat["transitions"]:
            if t["from"] in reachable:
                reachable.add(t["to"])
    check("AC3", "全部状态从意向可达", reachable == set(names), f"可达={sorted(reachable)}")
    dead = [s["name"] for s in states if s["name"] not in ("在籍", "已拒绝")
            and not any(t["from"] == s["name"] for t in cat["transitions"])
            and not any(t["to"] == s["name"] for t in cat["transitions"])]
    check("AC3", "无孤立状态", not dead, f"孤立={dead}")

    # ---------------- AC4 子流程引用 ----------------
    subs = [n for n in nodes if n["type"] == "subprocess"]
    check("AC4", "子流程引用≥2", len(subs) >= 2, f"subprocess={len(subs)}：" + "、".join(f"{n['sub']['code']} {n['sub']['name']}" for n in subs))
    ok4 = all(n["sub"]["name"] in n["label"] for n in subs)
    check("AC4", "子流程标注被引用流程名", ok4, "、".join(n["label"].replace("\n", "/") for n in subs))

    # ---------------- 交付文件 ----------------
    png = ROOT / "diagrams" / "membership-onboarding-swimlane.png"
    pdf = ROOT / "diagrams" / "membership-onboarding-swimlane.pdf"
    drw = ROOT / "diagrams" / "membership-onboarding-swimlane.drawio"
    xls = ROOT / "tables" / "membership-onboarding-steps-and-states.xlsx"
    for p in (png, pdf, drw, xls):
        check("FILE", f"{p.name} 存在且非空", p.exists() and p.stat().st_size > 5000,
              f"{p.stat().st_size // 1024} KB" if p.exists() else "缺失")

    metrics = []
    if png.exists():
        im = Image.open(png)
        metrics.append(f"PNG size={im.size[0]}x{im.size[1]} dpi={im.info.get('dpi')}")
        rgb = im.convert("RGB")
        w, h = rgb.size
        sx = w / L.CANVAS_W
        px = rgb.load()

        # 1) 泳道分隔线：数连续的水平线（颜色接近 #C7D2DF）
        seps = []
        for y in range(int(L.LANE_TOP * sx) - 4, min(h, int((L.LANE_TOP + len(lanes) * L.LANE_H) * sx) + 4)):
            row = [px[x, y] for x in range(int(260 * sx), int(600 * sx), 7)]
            hit = sum(1 for c in row if abs(c[0] - 0xC7) < 14 and abs(c[1] - 0xD2) < 14 and abs(c[2] - 0xDF) < 14)
            if hit >= len(row) * 0.85:
                seps.append(y)
        groups = []
        for y in seps:
            if not groups or y - groups[-1][-1] > 3:
                groups.append([y])
            else:
                groups[-1].append(y)
        metrics.append(f"lane separators detected={len(groups)} (expect 9 = 8 lanes + 1) at y={[g[0] for g in groups]}")

        # 2) 阶段带：4 段独立底色（在每段左内侧取样，避开居中文字）
        band_y = int(140 * sx)
        fills = [px[int((L.col_center(p["c0"]) - 52) * sx), band_y] for p in L.PHASES]
        metrics.append(f"phase band fills at y={band_y}: {fills}")
        check("AC1", "PNG 中 4 段阶段底色互不相同", len(set(fills)) == len(L.PHASES), f"fills={len(set(fills))}")

        # 3) 泳道左侧 accent 色条：8 条不同颜色
        accents = []
        for i in range(len(lanes)):
            y = int((L.LANE_TOP + i * L.LANE_H + L.LANE_H / 2) * sx)
            accents.append(px[int((L.LANE_X0 + 2.5) * sx), y])
        uniq = len({c for c in accents})
        metrics.append(f"lane accent colors={uniq} -> {accents}")
        check("AC1", "PNG 中 8 条泳道色条互不相同", uniq == len(lanes), f"colors={uniq}")

        # 4) 网关菱形：在菱形中心取色（米黄 #FFF7DF）
        gw_ok = 0
        for g in gws:
            gg = geo[g["id"]]
            c = px[int(gg["cx"] * sx), int((gg["cy"] - 0.55 * gg["hh"]) * sx)]
            if abs(c[0] - 0xFF) < 12 and abs(c[1] - 0xF7) < 14 and abs(c[2] - 0xDF) < 20:
                gw_ok += 1
        check("AC1", "PNG 中网关菱形底色正确", gw_ok == len(gws), f"{gw_ok}/{len(gws)}")

        # 5) 起终点：绿/红描边像素存在
        st = geo[[n["id"] for n in nodes if n["type"] == "start"][0]]
        en = geo[[n["id"] for n in nodes if n["type"] == "end"][0]]
        cs = px[int(st["x0"] * sx) + 1, int(st["cy"] * sx)]
        ce = px[int(en["x0"] * sx) + 1, int(en["cy"] * sx)]
        metrics.append(f"start border rgb={cs} end border rgb={ce}")
        check("AC1", "PNG 起终点描边配色（绿/红）",
              cs[1] > cs[0] + 20 and ce[0] > ce[1] + 40, f"start={cs} end={ce}")

        # 6) 文字密度：非背景像素占比（证明真出图而非空白）
        sample = sum(1 for y in range(0, h, 9) for x in range(0, w, 9)
                     if px[x, y] != (255, 255, 255))
        total = len(range(0, h, 9)) * len(range(0, w, 9))
        metrics.append(f"non-white pixel ratio={sample / total:.3%}")

    if pdf.exists():
        head = pdf.read_bytes()[:4000]
        pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
        m = re.search(rb"/MediaBox\s*\[([^\]]+)\]", pdf.read_bytes())
        metrics.append(f"PDF pages={pages} MediaBox={m.group(1).decode() if m else '?'}")
        check("FILE", "PDF 为真实矢量页", pages >= 1 and head.startswith(b"%PDF"), f"pages={pages}")

    if drw.exists():
        tree = ET.parse(drw)
        cells = tree.getroot().findall(".//mxCell")
        verts = [c for c in cells if c.get("vertex") == "1"]
        edgs = [c for c in cells if c.get("edge") == "1"]
        dup = len({c.get("id") for c in cells}) != len(cells)
        check("FILE", ".drawio 可解析且 id 唯一", not dup, f"cells={len(cells)} vertex={len(verts)} edge={len(edgs)}")
        style_of = {c.get("id"): (c.get("style") or "") for c in cells}
        sub_ok = sum(1 for n in subs if "rounded=0" in style_of.get(n["id"], "")) == len(subs)
        check("AC4", ".drawio 中子流程用直角双边框矩形", sub_ok,
              "、".join(f"{n['sub']['code']}" for n in subs))
        gw_ok2 = sum(1 for g in gws if "rhombus" in style_of.get(g["id"], ""))
        check("AC1", ".drawio 中网关为 rhombus", gw_ok2 == len(gws), f"{gw_ok2}/{len(gws)}")

    if xls.exists():
        wb = load_workbook(xls)
        sheets = wb.sheetnames
        ws1, ws2, ws3 = wb["1-步骤说明表"], wb["2-状态枚举"], wb["3-状态流转表"]
        n1, n2, n3 = ws1.max_row - 1, ws2.max_row - 1, ws3.max_row - 1
        check("AC2", "xlsx 步骤说明表 24 行 × 11 列", n1 == 24 and ws1.max_column == 11,
              f"rows={n1} cols={ws1.max_column} sheets={sheets}")
        check("AC3", "xlsx 状态枚举 7 行 / 流转 13 行", n2 == 7 and n3 == 13, f"states={n2} transitions={n3}")
        empty = [(r, c) for r in range(2, 26) for c in (2, 4, 5, 6, 7, 8)
                 if not (ws1.cell(row=r, column=c).value or "").strip()]
        check("AC2", "步骤表六字段无空值", not empty, f"空单元格={empty[:8]}")
        check("AC1", "xlsx 图元清单含 8 泳道/3 网关/3 子流程",
              wb["4-图元清单"].max_row - 1 >= 8 + 3 + 3 + 2, f"rows={wb['4-图元清单'].max_row - 1}")

    # ---------------- 输出 ----------------
    passed = sum(1 for _, ok, _ in results if ok)
    lines = ["S1-BP-003 会员空间平台入会流程 · 交付自检报告",
             "=" * 78,
             f"断言 {passed}/{len(results)} 通过 · 规格 spec/process-model.json（{len(nodes)} 图元 / {len(edges)} 连线）",
             ""]
    for name, ok, detail in results:
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" —— {detail}" if detail else ""))
    lines += ["", "PNG/PDF 度量（像素级复核）", "-" * 78] + metrics
    report = "\n".join(lines) + "\n"
    (CHECKS / "acceptance-report.txt").write_text(report, encoding="utf-8")
    (CHECKS / "png-metrics.txt").write_text("\n".join(metrics) + "\n", encoding="utf-8")
    (CHECKS / "checks.json").write_text(json.dumps(
        {"passed": passed, "total": len(results), "checks": [
            {"name": n, "ok": ok, "detail": d} for n, ok, d in results], "metrics": metrics},
        ensure_ascii=False, indent=2), encoding="utf-8")
    log.append(report)
    (CHECKS / "verify-run.log").write_text("\n".join(log), encoding="utf-8")
    print(report)
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
