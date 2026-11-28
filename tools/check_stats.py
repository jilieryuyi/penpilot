#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验全书统计口径是否一致（本地 / CI 都能跑）。

为什么需要它：
  这本书曾经同时存在三套数字 —— 页脚「18 章 8 卷」、章节表「18 章 6 卷」、
  OUTLINE「5 卷 / 18 章」，附录还同时叫过 A–F、A–E+F、A–G。人工核对漏一次就发出去。
  所以口径只留一个真源：`_data/book.yml` 的 `now:` 段；这个脚本负责当场对账。

用法：
  python tools/check_stats.py            # 在 books/ 目录下跑
  python tools/check_stats.py --quiet    # 只输出错误

检查项：
  1) book.yml 的 now.* 与 front matter / 锚点 / 附录标题的实际数量一致
  2) 附录 A–H 的编号与归属，以及每页 title 是否带「附录 X」
  3) 全站禁止出现的过期表述（附录 A–G、8 卷、5 卷、22 个书中页面 ……）
  4) 页脚/首页不许再现算数字（必须读 site.data.book.*）
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # books/
KERNEL = ROOT / "office-kernel"
DATA = ROOT / "_data" / "book.yml"

# 只扫这些后缀的站点文件（构建产物不算）
SCAN_SUFFIX = {".md", ".html", ".yml", ".json"}

# ★ 过期表述。左边是正则，右边是「正确写法」提示。
STALE = [
    (r"附录\s*A[–\-—]G", "附录 A–H（H = 参考文献与规范清单）"),
    (r"附录\s*A[–\-—]E\s*\+\s*F", "附录 A–F"),
    (r"\b8\s*卷", "6 卷（页脚曾把前言/附录也算成卷）"),
    (r"(?<!\d)5\s*卷", "6 卷"),
    (r"22\s*个书中页面", "23 个书中页面（含 references.md）"),
    (r"24\s*个\s*`?\.md", "25 个 .md"),
    (r"chapters\.size\s*\}\}\s*章\s*\{\{\s*vols\.size", "读 site.data.book.now.labels.footer，别现算"),
]

errors: list[str] = []
notes: list[str] = []


# ─────────────────────────── 极简 YAML 读取 ───────────────────────────
# 不引入 pyyaml：这个文件是我们自己写的，结构固定，几十行解析足够，
# 也避免别人 clone 下来没装依赖就跑不起来。
def parse_book_yml(text: str) -> dict:
    def uncomment(v: str) -> str:
        """去掉行尾注释（引号内的 # 不当注释）。"""
        q = False
        for i, ch in enumerate(v):
            if ch == '"':
                q = not q
            elif ch == "#" and not q and (i == 0 or v[i - 1] in " \t"):
                return v[:i].rstrip()
        return v.strip()

    out: dict = {"now": {}, "labels": {}, "target": {}, "volumes": [], "appendix": []}
    state = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        # 顶层键
        m = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if m:
            state = m.group(1)
            val = uncomment(m.group(2))
            if state in ("title", "subtitle"):
                out[state] = val.strip('"')
            continue
        if state == "now":
            m = re.match(r"^  labels:\s*$", line)
            if m:
                state = "now.labels"
                continue
            m = re.match(r"^  ([a-z_]+):\s*(.+)$", line)
            if m:
                v = uncomment(m.group(2)).strip('"')
                out["now"][m.group(1)] = int(v) if v.isdigit() else v
        elif state == "now.labels":
            m = re.match(r"^    ([a-z_]+):\s*(.+)$", line)
            if m:
                out["labels"][m.group(1)] = uncomment(m.group(2)).strip('"')
            elif re.match(r"^  [a-z_]+:", line):
                state = "now"
        elif state == "target":
            m = re.match(r"^  ([a-z_]+):\s*(.+)$", line)
            if m:
                v = uncomment(m.group(2)).strip('"')
                out["target"][m.group(1)] = int(v) if v.isdigit() else v
        elif state == "volumes":
            m = re.match(r"^  - vol:\s*(\d+)", line)
            if m:
                out["volumes"].append({"vol": int(m.group(1))})
            m = re.match(r"^    (name|chapters|range):\s*(.+)$", line)
            if m and out["volumes"]:
                v = uncomment(m.group(2)).strip('"')
                out["volumes"][-1][m.group(1)] = int(v) if v.isdigit() else v
        elif state == "appendix":
            m = re.match(r"^  - id:\s*([A-Z])", line)
            if m:
                out["appendix"].append({"id": m.group(1)})
            m = re.match(r"^    (title|page):\s*(.+)$", line)
            if m and out["appendix"]:
                out["appendix"][-1][m.group(1)] = uncomment(m.group(2)).strip('"')
    return out


def front_matter(path: Path) -> dict:
    fm: dict = {}
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---"):
        return fm
    body = text.split("\n")
    for line in body[1:]:
        if line.strip() == "---":
            break
        m = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if m:
            fm[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return fm


# ─────────────────────────── 主流程 ───────────────────────────
def main() -> int:
    quiet = "--quiet" in sys.argv
    if not DATA.exists():
        print(f"[FATAL] 找不到唯一真源：{DATA}")
        return 2
    data = parse_book_yml(DATA.read_text(encoding="utf-8"))
    now, labels, target = data["now"], data["labels"], data["target"]

    pages = []
    for p in sorted(KERNEL.glob("*.md")):
        fm = front_matter(p)
        pages.append((p, fm))
    md_files = len(pages)
    book_pages = [(p, fm) for p, fm in pages if fm.get("book") == "true"]
    chapters = [(p, fm) for p, fm in book_pages if "卷" in fm.get("vol", "")]
    appendix_pages = [(p, fm) for p, fm in book_pages if "附录" in fm.get("vol", "")]
    vols: dict[str, int] = {}
    vol_order: dict[str, float] = {}
    for _, fm in chapters:
        name = fm["vol"]
        vols[name] = vols.get(name, 0) + 1
        try:
            o = float(fm.get("order", 10 ** 6))
        except ValueError:
            o = 10 ** 6
        vol_order[name] = min(vol_order.get(name, o), o)
    # ★ 按 order 排，不按字符串排：「一三四二」的字典序是错的
    vol_names = sorted(vols, key=lambda n: vol_order[n])

    def anchor_count(name: str, tag: str) -> int:
        f = KERNEL / name
        if not f.exists():
            return -1
        return len(re.findall(r"\{#" + tag + r"-\d+\}", f.read_text(encoding="utf-8")))

    mm = anchor_count("mental-models.md", "mm")
    pm = anchor_count("postmortems.md", "pm")

    # 附录节数：三页里所有 `## 附录 X` 标题
    app_heads: list[tuple[str, str]] = []
    for name in ("appendix.md", "lab.md", "references.md"):
        f = KERNEL / name
        if not f.exists():
            errors.append(f"缺少附录页 {name}")
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^#{1,6}\s*附录\s*([A-Z])\s*(.*)$", line)
            if m:
                rest = m.group(2).strip()
                # 「附录 A–F」这种区间式标题不是单节标题，跳过
                if rest[:1] in {"–", "-", "—"}:
                    continue
                app_heads.append((m.group(1), rest))

    expect = {
        "chapters": (now.get("chapters"), len(chapters), "正文章数（vol 含「卷」）"),
        "volumes": (now.get("volumes"), len(vol_names), "正文档数（去重 vol）"),
        "mental_models": (now.get("mental_models"), mm, "mental-models.md 的 {#mm-N} 锚点"),
        "postmortems": (now.get("postmortems"), pm, "postmortems.md 的 {#pm-N} 锚点"),
        "appendix_sections": (now.get("appendix_sections"), len(app_heads), "附录节数（## 附录 X）"),
        "appendix_pages": (now.get("appendix_pages"), len(appendix_pages), "book:true 且 vol 含「附录」"),
        "pages": (now.get("pages"), len(book_pages), "book:true 页面数"),
        "md_files": (now.get("md_files"), md_files, "office-kernel/*.md 文件数"),
    }
    for key, (want, got, why) in expect.items():
        if want is None:
            errors.append(f"_data/book.yml 的 now.{key} 缺失")
        elif want != got:
            errors.append(f"now.{key}: book.yml 写 {want}，实际 {got}  —— {why}")

    # 卷次分布
    got_dist = [vols[n] for n in vol_names]
    want_dist = [v.get("chapters") for v in data["volumes"]]
    if got_dist != want_dist:
        errors.append(f"卷次章数分布不一致：book.yml {want_dist} vs 实际 {got_dist}")

    # 附录编号 ↔ 页面归属
    want_ids = [a["id"] for a in data["appendix"]]
    if want_ids != [chr(ord("A") + i) for i in range(len(want_ids))]:
        errors.append(f"book.yml 的附录编号不连续：{want_ids}")
    got_ids = sorted(i for i, _ in app_heads)
    if got_ids != want_ids:
        errors.append(f"附录编号不一致：book.yml {want_ids} vs 页面标题 {got_ids}")
    head_by_id = {i: t for i, t in app_heads}
    for a in data["appendix"]:
        want_title = a["title"]
        got_title = head_by_id.get(a["id"], "")
        # 关键词对得上即可（"单位换算表" vs "单位换算与精度表" 属措辞差异）
        if want_title[:2] not in got_title:
            errors.append(
                f"附录 {a['id']} 标题对不上：book.yml “{want_title}” vs 页面 “{got_title}”"
            )
    # 每页 title 必须带「附录」
    for p, fm in appendix_pages:
        if not fm.get("title", "").startswith("附录"):
            errors.append(f"{p.name} 的 title 未以「附录」开头：{fm.get('title')}")

    # 过期表述 + 现算残留
    for path in sorted(ROOT.rglob("*")):
        if path.suffix not in SCAN_SUFFIX or not path.is_file():
            continue
        if any(part in {".git", "_site", "node_modules", "vendor"} for part in path.parts):
            continue
        if path.name == "check_stats.py":
            continue
        rel = path.relative_to(ROOT)
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        # ★ BOM = 首行前多一个不可见字符：front matter 会失效、YAML 首键会丢，而且看不出来
        if raw[:3] == b"\xef\xbb\xbf":
            errors.append(f"{rel} 带 UTF-8 BOM（front matter / YAML 首键会失效）")
        lines = raw.decode("utf-8", errors="replace").splitlines()
        in_history = False
        for no, line in enumerate(lines, 1):
            if "<summary>📜 历史存档" in line:
                in_history = True
            if in_history and re.match(r"^\s*</details>", line):
                in_history = False
            for pat, hint in STALE:
                if re.search(pat, line):
                    # 历史存档区允许出现旧数字（它讲的就是当时的决定）
                    if in_history and re.search(r"\d", line):
                        notes.append(f"{rel}:{no} 历史存档（可忽略）：{line.strip()[:60]}")
                        continue
                    errors.append(f"{rel}:{no} 过期表述 → 应为 {hint}\n    {line.strip()[:100]}")

    # 汇报
    if not quiet:
        print(f"真源：{DATA.relative_to(ROOT)}")
        print(
            f"  现状：{now.get('chapters')} 章 / {now.get('volumes')} 卷 / "
            f"心智模型 {now.get('mental_models')} / 事故 {now.get('postmortems')} / "
            f"{labels.get('appendix')}（{now.get('appendix_pages')} 页 {now.get('appendix_sections')} 节）"
        )
        print(f"  页面：book:true {len(book_pages)} / .md 共 {md_files}")
        print(f"  目标：{target.get('label')}（{target.get('chapters')} 章 {target.get('volumes')} 卷）")
        print("  卷次：" + " | ".join(f"{n} → {vols[n]} 章" for n in vol_names))

    if errors:
        print(f"\n[FAIL] {len(errors)} 处不一致：")
        for e in errors:
            print("  ✗ " + e)
        return 1
    print("\n[OK] 统计口径一致，附录 A–H 编号与归属正确，无过期表述。")
    if notes:
        print(f"（另有 {len(notes)} 处历史存档中的旧数字，已按设计保留）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
