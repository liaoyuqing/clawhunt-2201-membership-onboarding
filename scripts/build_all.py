# -*- coding: utf-8 -*-
"""一条命令重建全部交付物并自检：python scripts/build_all.py"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ("渲染泳道图 PNG/PDF", ["scripts/render_swimlane.py"]),
    ("生成 draw.io 源文件", ["scripts/build_drawio.py"]),
    ("生成 Excel 台账", ["scripts/build_xlsx.py"]),
    ("交付自检", ["scripts/verify.py"]),
]


def main() -> int:
    for title, cmd in STEPS:
        print(f"==> {title}: python {' '.join(cmd)}")
        r = subprocess.run([sys.executable, *cmd], cwd=ROOT)
        if r.returncode != 0:
            print(f"!! {title} 失败（exit {r.returncode}）")
            return r.returncode
    print("==> 全部完成：见 docs/checks/acceptance-report.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
