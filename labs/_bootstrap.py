"""labs 公共引导：把教程根与 findesk 运行时加入 sys.path，保证 `python3 labs/stageNN_*.py` 可直接运行。

依赖解析顺序：
1. 当前 Python 环境已安装的 `findesk` 包（如 `pip install -e ../findesk`）
2. 环境变量 `FINDESK_ROOT` 指定的源码目录
3. 同级兄弟目录 `../findesk`

阶段编号以 **Anthropic / Claude Academy 官方课程顺序** 为准（见 docs/00-教程总纲.md）。
"""
from __future__ import annotations

import importlib.util
import inspect
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ensure_findesk_importable() -> None:
    if importlib.util.find_spec("findesk") is not None:
        return
    candidates: list[Path] = []
    env_root = os.environ.get("FINDESK_ROOT", "").strip()
    if env_root:
        candidates.append(Path(env_root).expanduser().resolve())
    candidates.append((ROOT.parent / "findesk").resolve())
    for cand in candidates:
        if (cand / "findesk").is_dir():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            return
    raise ModuleNotFoundError(
        "未找到 `findesk` 运行时。请先安装主项目：\n"
        "  pip install -e ../findesk\n"
        "或通过环境变量指定主项目路径：\n"
        "  FINDESK_ROOT=/path/to/findesk python3 labs/stage01_concepts.py"
    )


_ensure_findesk_importable()


def _stage_from_caller() -> str | None:
    try:
        name = Path(inspect.stack()[2].filename).name
        m = re.match(r"stage(\d+)([a-z]?)", name)
        if m:
            return f"{int(m.group(1)):02d}{m.group(2)}"
    except Exception:
        pass
    return None


def header(stage: int, title: str, official: str, community: str, start: str) -> None:
    label = _stage_from_caller() or f"{stage:02d}"
    print("=" * 72)
    print(f"Stage {label} · {title}   [官方课程线：Anthropic / Claude Academy]")
    print("-" * 72)
    print(f"官方依据 : {official}")
    print(f"社区依据 : {community}")
    print(f"你的起点 : {start}")
    print("=" * 72)


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))
