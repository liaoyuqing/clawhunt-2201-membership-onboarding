# -*- coding: utf-8 -*-
"""生成《会员入会 · 步骤与状态台账.xlsx》（openpyxl），四张工作表：
1 步骤说明表（AC2）  2 状态枚举（AC3）  3 状态流转表（AC3）  4 图元清单（AC1/AC4）
所有文字与 spec/*.json 同源，改 JSON 后重跑本脚本即可。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.dimensions import ColumnDimension

ROOT = Path(__file__).resolve().parents[1]
LANE_NAME = {
    "MEMBER": "会员企业", "BD": "招商", "AM": "会员经理", "MGMT": "管理层",
    "FIN": "财务", "FRONT": "前台", "OPS": "运营", "PLATFORM": "会员空间平台",
}
HEAD_FILL = PatternFill("solid", fgColor="16324F")
HEAD_FONT = Font(name="Microsoft YaHei", size=10, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Microsoft YaHei", size=9.5, color="22303C")
ZEBRA = PatternFill("solid", fgColor="F4F7FB")
THIN = Side(style="thin", color="C7D2DF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP_TOP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)


def load():
    model = json.loads((ROOT / "spec" / "process-model.json").read_text(encoding="utf-8"))
    cat = json.loads((ROOT / "spec" / "step-catalog.json").read_text(encoding="utf-8"))
    return model, cat


def write_sheet(ws, headers, widths, rows, center_cols=()):
    for i, (h, w) in enumerate(zip(headers, widths), start=1):
        c = ws.cell(row=1, column=i, value=h)
        c.fill, c.font, c.border = HEAD_FILL, HEAD_FONT, BORDER
        c.alignment = CENTER
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 26
    for r, row in enumerate(rows, start=2):
        lines = 1
        for i, val in enumerate(row, start=1):
            c = ws.cell(row=r, column=i, value=val)
            c.font, c.border = BODY_FONT, BORDER
            c.alignment = CENTER if i in center_cols else WRAP_TOP
            if r % 2 == 0:
                c.fill = ZEBRA
            text = str(val)
            per_line = max(4, int(widths[i - 1] / 1.55))
            lines = max(lines, min(6, (len(text) // per_line) + 1 + text.count("\n")))
        ws.row_dimensions[r].height = min(96, 15 * lines + 4)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    ws.sheet_view.zoomScale = 90


def build(out_path: Path):
    model, cat = load()
    wb = Workbook()

    # 1 步骤说明表 ---------------------------------------------------------
    ws = wb.active
    ws.title = "1-步骤说明表"
    rows = []
    for s in cat["steps"]:
        rows.append([
            s["id"], LANE_NAME[s["lane"]], s["title"],
            "\n".join("· " + x for x in s["inputs"]),
            "\n".join("· " + x for x in s["outputs"]),
            s["module"], s["sla"], s["exception"], s["status"],
            s["sub"] or "—", s["source"],
        ])
    write_sheet(ws, ["步骤", "执行岗位", "步骤名称", "输入", "输出", "承载模块",
                     "时限", "例外处理", "会员状态", "引用子流程", "来源"],
                [7, 12, 30, 34, 30, 26, 20, 40, 14, 14, 12], rows, center_cols=(1, 2, 9, 10))

    # 2 状态枚举 -----------------------------------------------------------
    ws2 = wb.create_sheet("2-状态枚举")
    rows2 = [[s["code"], s["name"], s["desc"], s["entry"], s["exit"],
              "是" if s["code"] in ("ACTIVE", "REJECTED") else "否"] for s in cat["states"]]
    write_sheet(ws2, ["状态码", "状态名", "定义", "进入条件", "离开条件", "终态"],
                [12, 10, 44, 32, 32, 7], rows2, center_cols=(1, 2, 6))

    # 3 状态流转表 ---------------------------------------------------------
    ws3 = wb.create_sheet("3-状态流转表")
    rows3 = [[t["id"], t["from"], "→", t["to"], t["event"], t["cond"],
              t["op"], t["module"], t["sla"], t.get("notify", "")] for t in cat["transitions"]]
    write_sheet(ws3, ["流转号", "起始状态", "", "目标状态", "触发事件", "触发条件",
                      "操作岗位", "承载模块", "时限", "通知对象"],
                [8, 12, 3, 12, 22, 44, 20, 24, 20, 22], rows3, center_cols=(1, 2, 3, 4))

    # 4 图元清单 -----------------------------------------------------------
    ws4 = wb.create_sheet("4-图元清单")
    rows4 = []
    for lane in model["lanes"]:
        n = sum(1 for x in model["nodes"] if x["lane"] == lane["id"])
        rows4.append(["泳道", lane["id"], lane["name"], lane["role"], f"承载 {n} 个图元"])
    for n in model["nodes"]:
        if n["type"] == "gateway":
            rows4.append(["排他网关", n["id"], n["name"], LANE_NAME[n["lane"]],
                          "菱形 + 内部 X 标记，两条及以上互斥出边"])
    for n in model["nodes"]:
        if n["type"] == "subprocess":
            rows4.append(["子流程引用", n["sub"]["code"], n["sub"]["name"], LANE_NAME[n["lane"]],
                          "双边框矩形，标注被引用流程名：" + n["sub"]["name"]])
    for n in model["nodes"]:
        if n["type"] in ("start", "end"):
            rows4.append(["事件", n["id"], n["label"].replace("\n", ""), LANE_NAME[n["lane"]],
                          "起点（绿色）" if n["type"] == "start" else "终点（红色双描边）"])
    write_sheet(ws4, ["图元类型", "编号", "名称", "所在泳道", "说明"],
                [14, 10, 34, 14, 44], rows4, center_cols=(1, 2, 4))

    # 5 说明 ---------------------------------------------------------------
    ws5 = wb.create_sheet("5-说明")
    notes = [
        ("文件用途", "S1-BP-003 会员空间平台入会流程：步骤说明、状态枚举与流转、图元清单，与 diagrams/*.drawio 同源"),
        ("数据来源", "spec/step-catalog.json（步骤 / 状态 / 流转）与 spec/process-model.json（泳道 / 图元）"),
        ("生成方式", "python scripts/build_xlsx.py；禁止手工改单元格，改 JSON 后重新生成"),
        ("字段口径", "时限含需求原文给定值（S04 资格审核 2 个工作日、S15 账号开通 1 个工作日、S23 入驻后 7 天回访）"),
        ("状态口径", "7 个状态覆盖 G1/G2/G3 三个判定的全部落点；ACTIVE 与 REJECTED 为终态，REJECTED 满 6 个月可复活至意向"),
        ("虚构声明", "全部企业与人员信息为虚构样例，不含任何真实客户名称、真实个人信息或密钥"),
        ("修订来源", "「来源」列当前取值为「访谈：流程还原」，表示按需求原文与行业通识还原；"
                    "S1-INT 调研工单产出访谈纪要或 SOP 卡片后，按其修订对应行并把原值保留在同一单元格内，格式为"
                    "「访谈：流程还原 / SOP：<卡片编号>」"),
        ("上游依赖", "S1-INT（调研与访谈工具）以 mock 形式对接：入参为访谈纪要 / SOP 卡片（Markdown 或 JSON），"
                    "本仓库不包含任何真实访谈内容"),
    ]
    ws5.column_dimensions["A"].width = 14
    ws5.column_dimensions["B"].width = 96
    for i, (k, v) in enumerate(notes, start=1):
        a = ws5.cell(row=i, column=1, value=k)
        b = ws5.cell(row=i, column=2, value=v)
        a.font = Font(name="Microsoft YaHei", size=9.5, bold=True, color="16324F")
        b.font = BODY_FONT
        b.alignment = WRAP_TOP
        ws5.row_dimensions[i].height = min(60, 16 * (len(v) // 60 + 1) + 6)

    wb.properties.title = "会员入会 · 步骤与状态台账"
    wb.properties.creator = "ClawForge / S1-BP-003"
    wb.properties.subject = "会员空间平台 入会流程 步骤说明表 状态流转表"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "tables" / "membership-onboarding-steps-and-states.xlsx"))
    args = ap.parse_args()
    p = build(Path(args.out))
    print(f"xlsx {p.name} {p.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
