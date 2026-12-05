# -*- coding: utf-8 -*-
"""匿名可读性复核：不带任何凭据，直接拉取发布后的仓库归档与 README。

用法：python scripts/anon_check.py [owner/repo]
证据留存：python scripts/anon_check.py > docs/checks/anon-access.txt

优先用 curl（--max-time 防挂起），没有 curl 时回退到 urllib。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
import urllib.request

OWNER_REPO = sys.argv[1] if len(sys.argv) > 1 else "liaoyuqing/clawhunt-2201-membership-onboarding"
TARGETS = [
    ("codeload 源码归档", "https://codeload.github.com/{r}/tar.gz/refs/heads/main"),
    ("raw README", "https://raw.githubusercontent.com/{r}/main/README.md"),
    ("raw 泳道图 PNG", "https://raw.githubusercontent.com/{r}/main/diagrams/membership-onboarding-swimlane.png"),
    ("raw 步骤与状态表", "https://raw.githubusercontent.com/{r}/main/tables/membership-onboarding-steps-and-states.xlsx"),
    ("raw 自检报告", "https://raw.githubusercontent.com/{r}/main/docs/checks/acceptance-report.txt"),
]
CURL = shutil.which("curl") or shutil.which("curl.exe")


def via_curl(url: str) -> tuple[int, int]:
    out = subprocess.run(
        [CURL, "-sS", "-L", "-o", "NUL", "-w", "%{http_code} %{size_download}", "--max-time", "40", url],
        capture_output=True, text=True, timeout=60)
    parts = (out.stdout or "").split()
    return (int(parts[0]), int(parts[1])) if len(parts) == 2 else (0, 0)


def via_urllib(url: str) -> tuple[int, int]:
    req = urllib.request.Request(url, headers={"User-Agent": "clawhunt-anon-check/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.status, int(resp.headers.get("Content-Length") or len(resp.read(65536)))


def main() -> int:
    print(f"匿名可读性复核 · {OWNER_REPO} · {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"请求均不带 Authorization 头（未登录访客视角），传输工具：{'curl' if CURL else 'urllib'}")
    print("-" * 76)
    bad = 0
    for name, tpl in TARGETS:
        url = tpl.format(r=OWNER_REPO)
        try:
            code, size = via_curl(url) if CURL else via_urllib(url)
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {name} 请求异常 {e}\n       {url}")
            bad += 1
            continue
        if code != 200:
            bad += 1
        print(f"[{'PASS' if code == 200 else 'FAIL'}] HTTP {code} {size:>9,} bytes  {name}")
        print(f"       {url}")
    print("-" * 76)
    print(f"结论：{len(TARGETS) - bad}/{len(TARGETS)} 个目标匿名可达")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
