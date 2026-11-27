# -*- coding: utf-8 -*-
"""把「第 N 部」整体改成「第 N+1 章」，并给所有小节标题补显式锚点 id。

规则：
  旧 部 0..17  ->  新 章 1..18   （部号 +1，部 -> 章）
  小节 N.M     ->  (N+1).M
  #ch-N-M      ->  #ch-(N+1)-M
  附录 A–F / 附录 G 的 L1–L4 / 事故 1–9 / 模型 1–8 补 {#app-x} / {#lab-n} / {#pm-n} / {#mm-n}
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OK = ROOT / "office-kernel"

CN = "零一二三四五六七八九十十一十二十三十四十五十六十七十八".replace("十一", "十一")
CN_NUM = {i: s for i, s in enumerate(
    ["零", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十",
     "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九"])}

SEP = r"[\s\u3000]*"


def cn(n: int) -> str:
    return CN_NUM.get(n, str(n))


def shift_links_text(t: str) -> str:
    # 链接锚点 #ch-N-M
    t = re.sub(r"#ch-(\d{1,2})-(\d{1,2})",
               lambda m: "#ch-%d-%s" % (int(m.group(1)) + 1, m.group(2)), t)
    # 链接文本 [N.M ...]
    t = re.sub(r"\[(\d{1,2})\.(\d{1,2})(?=[\]\s\u3000])",
               lambda m: "[%d.%s" % (int(m.group(1)) + 1, m.group(2)), t)
    # §N.M
    t = re.sub(r"§\s?(\d{1,2})\.(\d{1,2})",
               lambda m: "§%d.%s" % (int(m.group(1)) + 1, m.group(2)), t)
    # 图 N-M（图的编号取自所在小节）
    t = re.sub(r"图\s?(\d{1,2})-(\d{1,2})",
               lambda m: "图 %d-%s" % (int(m.group(1)) + 1, m.group(2)), t)
    # 详见 N.M / 见 N.M / 对应 N.M ...
    t = re.sub(r"(详见|参见|另见|见|对应|按|如|即|就是|跳到)\s?(\d{1,2})\.(\d{1,2})(?=[。、，,）)\s\u3000节的])",
               lambda m: m.group(1) + " %d.%s" % (int(m.group(2)) + 1, m.group(3)), t)
    return t


def shift_headings(t: str) -> str:
    def repl(m):
        hashes, n, s, rest = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        rest = re.sub(r"\s*\{#ch-[^}]*\}\s*$", "", rest)
        return "%s %d.%s%s {#ch-%d-%s}" % (hashes, n + 1, s, rest, n + 1, s)
    return re.sub(r"^(#{2,6})[ \u3000]+(\d{1,2})\.(\d{1,2})(.*)$", repl, t, flags=re.M)


def add_extra_ids(t: str) -> str:
    t = re.sub(r"^(##)[ \u3000]+附录[ \u3000]+([A-F])\b(.*)$",
               lambda m: "## 附录 %s%s {#app-%s}" % (m.group(2), m.group(3), m.group(2).lower()),
               t, flags=re.M)
    t = re.sub(r"^(##)[ \u3000]+(L[1-4])\b(.*)$",
               lambda m: "## %s%s {#lab-%s}" % (m.group(2), m.group(3), m.group(2)[1]),
               t, flags=re.M)
    t = re.sub(r"^(##)[ \u3000]+事故[ \u3000]+(\d{1,2})\b(.*)$",
               lambda m: "## 事故 %s%s {#pm-%s}" % (m.group(2), m.group(3), m.group(2)),
               t, flags=re.M)
    t = re.sub(r"^(##)[ \u3000]+模型[ \u3000]+(\d{1,2})\b(.*)$",
               lambda m: "## 模型 %s%s {#mm-%s}" % (m.group(2), m.group(3), m.group(2)),
               t, flags=re.M)
    return t


def shift_wording(t: str) -> str:
    t = re.sub(r"第" + SEP + r"(\d{1,2})" + SEP + r"部",
               lambda m: "第 %s 章" % cn(int(m.group(1)) + 1), t)
    for a, b in [("本部小结", "本章小结"), ("本部", "本章"),
                 ("部号", "章号"), ("部次", "章次"),
                 ("每部", "每章"), ("各部", "各章"),
                 ("哪部", "哪章"), ("读某部", "读某章"),
                 ("三部曲", "三部曲")]:
        t = t.replace(a, b)
    return t


def main():
    files = sorted(OK.glob("*.md"))
    for f in files:
        src = f.read_text(encoding="utf-8")
        t = shift_links_text(src)
        t = re.sub(r'^(^sub:[ \\u3000]*)"?(\d{1,2})"?$',
                    lambda m: m.group(1) + '"%d"' % (int(m.group(2)) + 1),
                    t, flags=re.M)
        t = shift_headings(t)
        t = add_extra_ids(t)
        t = shift_wording(t)
        if f.name in ("README.md", "OUTLINE.md", "mental-models.md", "postmortems.md",
                      "appendix.md", "lab.md"):
            pass
        f.write_text(t, encoding="utf-8", newline="\n")
        print("rewritten:", f.name)


if __name__ == "__main__":
    main()
