"""从 spec/process-model.json 生成 draw.io 源文件（.drawio XML），与 PNG/PDF 同源同坐标。

说明：泳道用「底色矩形 + 左侧岗位标签列」表达（不依赖 swimlane 容器），
因此 draw.io 打开后与 G2/G3 两条产线的渲染结果一致；所有图元均带 id，可直接编辑。
"""
from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import layout as L

ACCENT = {
    "MEMBER": "#2F6FA8", "BD": "#C07A1E", "AM": "#2E7D6B", "MGMT": "#6B4FA0",
    "FIN": "#2F7D4F", "FRONT": "#1F7A8C", "OPS": "#A04B7A", "PLATFORM": "#4A5568",
}
PHASE_FILL = ["#EEF4FA", "#F3EFF9", "#EFF6F1", "#FBF3EC"]


def esc(text: str) -> str:
    return escape(text, {'"': "&quot;"})


def cell(cid, value, style, x, y, w, h):
    return (f'        <mxCell id="{cid}" value={value} style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" as="geometry"/></mxCell>')


def label_html(node) -> str:
    t = node["type"]
    if t in ("start", "end"):
        lines = L.wrap_label(node["label"], 7.0)
    elif t == "subprocess":
        head, body = node["label"].split("\n", 1)
        lines = L.wrap_label(head, 10.6) + L.wrap_label(body, 9.5)
    elif t == "task":
        lines = L.wrap_label(node["label"], 9.5)
    else:
        lines = [node["label"]]
    return "&lt;br&gt;".join(esc(line) for line in lines)


def build(model) -> str:
    geo = L.geometry(model)
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<mxfile host="app.diagrams.net" agent="clawhunt-s1-bp-003" version="24.7.17" type="device">',
           '  <diagram id="membership-onboarding" name="会员入会流程泳道图">',
           f'    <mxGraphModel dx="{L.CANVAS_W}" dy="{L.CANVAS_H}" grid="1" gridSize="10" guides="1" '
           f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{L.CANVAS_W}" '
           f'pageHeight="{L.CANVAS_H}" math="0" shadow="0">',
           '      <root>',
           '        <mxCell id="0" />',
           '        <mxCell id="1" parent="0" />']

    out.append(cell("title", quoteattr(esc(model["meta"]["title"])),
                    "text;html=1;fontSize=28;fontStyle=1;align=left;verticalAlign=middle;fontColor=#16324F;",
                    L.LANE_X0, 14, 1600, 44))
    out.append(cell("subtitle", quoteattr(esc(model["meta"]["subtitle"])),
                    "text;html=1;fontSize=14;align=left;verticalAlign=middle;fontColor=#5B6B7C;",
                    L.LANE_X0, 58, 1400, 26))
    meta = ("8 条岗位泳道 · 24 个步骤 · 3 个排他网关 · 3 处子流程引用 · "
            "起点：潜在会员确认入会意向 · 终点：会员经理完成入驻后首次回访")
    out.append(cell("meta", quoteattr(esc(meta)),
                    "text;html=1;fontSize=11;align=left;verticalAlign=middle;fontColor=#5B6B7C;",
                    L.LANE_X0, 86, 2200, 22))

    for i, ph in enumerate(L.PHASES):
        px0 = L.col_center(ph["c0"]) - 58
        px1 = L.col_center(ph["c1"]) + 58
        out.append(cell(f"phase{i + 1}", quoteattr(esc(ph["name"])),
                        f"rounded=1;whiteSpace=wrap;html=1;arcSize=12;fillColor={PHASE_FILL[i % 4]};"
                        "strokeColor=none;fontSize=11;fontColor=#44576B;fontStyle=1;",
                        px0, 126, px1 - px0, 30))

    # 泳道：底色 + 左侧岗位标签列
    for i, lane in enumerate(model["lanes"]):
        x, y, w, h = L.lane_rect(i, model)
        fill = "#FFFFFF" if i % 2 == 0 else "#F8FAFC"
        out.append(cell(f'lane_{lane["id"]}', '""',
                        f"rounded=0;whiteSpace=wrap;html=1;fillColor={fill};strokeColor=#C7D2DF;", x, y, w, h))
        out.append(cell(f'lane_{lane["id"]}_hdr', '""',
                        "rounded=0;whiteSpace=wrap;html=1;fillColor=#EDF2F8;strokeColor=#C7D2DF;",
                        x, y, L.LANE_LABEL_W, h))
        out.append(cell(f'lane_{lane["id"]}_bar', '""',
                        f"rounded=0;whiteSpace=wrap;html=1;fillColor={ACCENT[lane['id']]};strokeColor=none;",
                        x, y, 5, h))
        out.append(cell(f'lane_{lane["id"]}_name', quoteattr(esc(lane["name"])),
                        "text;html=1;fontSize=15;fontStyle=1;align=left;verticalAlign=middle;fontColor=#16324F;",
                        x + 16, y + h / 2 - 26, L.LANE_LABEL_W - 24, 26))
        role_html = "&lt;br&gt;".join(esc(t) for t in L.wrap_label(lane["role"], 20.0))
        out.append(cell(f'lane_{lane["id"]}_role', f'"{role_html}"',
                        "text;html=1;fontSize=8;align=left;verticalAlign=top;fontColor=#5B6B7C;",
                        x + 16, y + h / 2 + 2, L.LANE_LABEL_W - 24, h / 2 - 10))

    # 连线（先画线，后画框，保证线在框下）
    for e in model["edges"]:
        s, t = geo[e["from"]], geo[e["to"]]
        route = e["route"]
        pts = L.route_points(route, s, t)
        dashed = route in ("corner_ld", "corner_ul", "loop")
        if route == "h":
            ex, ey, nx, ny, way = 1, 0.5, 0, 0.5, []
        elif route == "raise":
            ex, ey, nx, ny, way = 1, 0.5, 0, 0.5, [pts[1], pts[2]]
        elif route == "drop":
            ex, ey, nx, ny, way = 0.5, 1, 0, 0.5, [pts[1]]
        elif route == "corner_ld":
            ey = (s["cy"] - 16 - s["y0"]) / (s["y1"] - s["y0"])
            ex, nx, ny, way = 0, 0.5, 0, [pts[1]]
        elif route == "corner_ul":
            ex, ey, nx, ny, way = 0.5, 0, 1, 0.5, [pts[1]]
        else:
            ex, ey, nx, ny, way = 0.5, 0, 0.5, 0, [pts[1], pts[2]]
        style = ("edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;"
                 "endArrow=block;endFill=1;strokeColor=#56687C;strokeWidth=1;fontSize=9;"
                 "labelBackgroundColor=#FFFFFF;"
                 f"exitX={ex:.3f};exitY={ey:.3f};exitDx=0;exitDy=0;entryX={nx:.3f};entryY={ny:.3f};"
                 "entryDx=0;entryDy=0;" + ("dashed=1;dashPattern=6 4;" if dashed else ""))
        label = e.get("label", "")
        val = quoteattr(esc(label)) if label else '""'
        out.append(f'        <mxCell id="edge_{e["from"]}_{e["to"]}" value={val} style="{style}" edge="1" '
                   f'parent="1" source="{e["from"]}" target="{e["to"]}">')
        out.append('          <mxGeometry relative="1" as="geometry">')
        if way:
            out.append('            <Array as="points">')
            for (px, py) in way:
                out.append(f'              <mxPoint x="{px:.0f}" y="{py:.0f}" />')
            out.append('            </Array>')
        out.append('          </mxGeometry>')
        out.append('        </mxCell>')

    # 节点
    for n in model["nodes"]:
        r = geo[n["id"]]
        t = n["type"]
        x, y, w, h = r["x0"], r["y0"], r["x1"] - r["x0"], r["y1"] - r["y0"]
        if t == "task":
            style = ("rounded=1;whiteSpace=wrap;html=1;arcSize=12;fillColor=#EAF2FB;"
                     "strokeColor=#3C6E9F;fontSize=10;fontColor=#22303C;spacing=2;")
        elif t == "start":
            style = ("rounded=1;whiteSpace=wrap;html=1;arcSize=36;fillColor=#E4F3E8;"
                     "strokeColor=#2F7D4F;strokeWidth=2;fontSize=9;fontColor=#22303C;spacing=1;")
        elif t == "end":
            style = ("rounded=1;whiteSpace=wrap;html=1;arcSize=36;fillColor=#FBEBE9;"
                     "strokeColor=#A93A2E;strokeWidth=3;fontSize=9;fontColor=#22303C;spacing=1;")
        elif t == "gateway":
            style = ("rhombus;whiteSpace=wrap;html=1;fillColor=#FFF7DF;strokeColor=#B8860B;"
                     "fontSize=15;fontStyle=1;fontColor=#8A6410;")
        else:
            style = ("rounded=0;whiteSpace=wrap;html=1;fillColor=#F3ECFA;strokeColor=#6C4A9C;"
                     "fontSize=9;fontColor=#3B2A57;spacing=2;")
        out.append(cell(n["id"], f'"{label_html(n)}"', style, x, y, w, h))
        if t == "subprocess":
            out.append(cell(f'{n["id"]}_inner', '""',
                            "rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#6C4A9C;"
                            "strokeWidth=1;pointerEvents=0;", x + 5, y + 5, w - 10, h - 10))
            out.append(cell(f'{n["id"]}_code', quoteattr(n["sub"]["code"]),
                            "rounded=0;whiteSpace=wrap;html=1;fillColor=#6C4A9C;strokeColor=none;"
                            "fontSize=6;fontColor=#FFFFFF;pointerEvents=0;",
                            x + w - 40, y + h - 14, 34, 11))
        elif t == "gateway":
            out.append(cell(f'{n["id"]}_name', quoteattr(esc(n["name"])),
                            "text;html=1;fontSize=9;fontStyle=1;align=center;verticalAlign=bottom;"
                            "fontColor=#8A6410;labelBackgroundColor=#FFFFFF;",
                            x - 20, y - 26, w + 40, 22))

    foot = ("数据均为虚构样例，不含任何真实企业或个人信息 · 图元：开始/结束事件、任务、排他网关（X）、"
            "子流程引用（双边框） · 与 spec/process-model.json 同源生成")
    out.append(cell("footer", quoteattr(esc(foot)),
                    "text;html=1;fontSize=9;align=left;verticalAlign=middle;fontColor=#5B6B7C;",
                    L.LANE_X0, L.CANVAS_H - 44, 2600, 20))
    out += ['      </root>', '    </mxGraphModel>', '  </diagram>', '</mxfile>']
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(L.ROOT / "diagrams"))
    args = ap.parse_args()
    model, _ = L.load_model()
    xml = build(model)
    out = Path(args.out_dir) / "membership-onboarding-swimlane.drawio"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(xml, encoding="utf-8")
    print(f"drawio {out.name} {out.stat().st_size / 1024:.1f} KB lines={xml.count(chr(10))}")


if __name__ == "__main__":
    main()
