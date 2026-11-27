#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 office-kernel/*.md 重建成 Jekyll 页面：
  1) 缺 front matter 的补上（title/sub/vol/order/book/date/desc/tags）
  2) 全书主线按 0→17→附录→实验台 重排 nav_prev / nav_next
  3) 正文链接 .md -> .html（总目录链接统一指向 catalog）
  4) 正文首行补 <div class="qr-float">{% include qr.html %}</div>

用法：python tools/build_pages.py
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "office-kernel")
DATE = "2026-11-27"
TAGS = '["Office", "文档引擎"]'
QR = '<div class="qr-float">{% include qr.html %}</div>'

# 需要补 front matter / 校正元信息的页面（未列出的只做链接转换与 nav 补丁）
SPEC = {
    "mental-models.md": dict(title="一分钟心智模型", sub="序", vol="前言 · 速读与复盘", order=-2,
                             desc="四行一个类比：容器、排版、渲染、回写分别在干什么，以及类比在哪里失效。"),
    "postmortems.md": dict(title="事故解剖室", sub="序", vol="前言 · 速读与复盘", order=-1,
                           desc="真实事故按同一套结构解剖，重点在“误判方向”那一节。"),
    "ch01-format-map.md": dict(title="第 1 部 格式全景", sub="1", vol="上卷 · 格式与解析", order=1,
                               desc="先画地图再动铲子：字节形态、格式身份证与规范参考。"),
    "part10-layout.md": dict(title="第 10 部 排版引擎", sub="10", vol="中卷 · 模型与排版", order=10,
                             desc="行盒、断行、分页与浮动：把模型变成几何。"),
    "part11-render.md": dict(title="第 11 部 渲染后端", sub="11", vol="中卷 · 模型与排版", order=11,
                             desc="光栅化、字形、绘制与后端差异。"),
    "part12-edit-product.md": dict(title="第 12 部 编辑与产品化", sub="12", vol="下卷 · 编辑与产品化", order=12,
                                   desc="回写、交互、宿主与产品化落地。"),
    "part13-methodology.md": dict(title="第 13 部 方法论", sub="13", vol="下卷 · 编辑与产品化", order=13,
                                  desc="保真度测试、探针、基准与踩坑沉淀。"),
    "part14-ai-bridge.md": dict(title="第 14 部 确定性内核 × 概率性模型", sub="14", vol="第四卷 · AI 原生内核", order=14,
                                desc="把内核包成模型能用的桥：约束、校验与可解释的失败。"),
    "part15-agent-tools.md": dict(title="第 15 部 Agent 原子工具设计学", sub="15", vol="第四卷 · AI 原生内核", order=15,
                                  desc="工具契约、粒度、幂等与撤销：给模型一把好用的铲子。"),
    "part16-sandbox-diff.md": dict(title="第 16 部 事务、Diff 与人机回环", sub="16", vol="第四卷 · AI 原生内核", order=16,
                                   desc="事务、差分、回滚与确认：让改坏的东西能撤回。"),
    "part17-architecture-perf.md": dict(title="第 17 部 架构演进与性能硬仗", sub="17", vol="第五卷 · 架构与性能硬仗", order=17,
                                        desc="复盘卷：运行形态、大文档流水线、增量重算与四场性能战役。"),
    "appendix.md": dict(title="附录 A–F", sub="附", vol="附录", order=18,
                        desc="术语表、踩坑总表、检查清单与常用规范索引。"),
    "lab.md": dict(title="附录 G 动手实验台", sub="附G", vol="附录", order=19,
                   desc="四级动手实验：从认得字节到写回文档，每级都能验证一件事。"),
}

CHAIN = (["part00-intro.md", "ch01-format-map.md"]
         + ["part02-foundation.md", "part03-ooxml.md", "part04-binary-office.md", "part05-pdf.md",
            "part06-ebook.md", "part07-comic-metafile.md", "part08-lightweight-text.md", "part09-model.md",
            "part10-layout.md", "part11-render.md", "part12-edit-product.md", "part13-methodology.md",
            "part14-ai-bridge.md", "part15-agent-tools.md", "part16-sandbox-diff.md", "part17-architecture-perf.md"]
         + ["appendix.md", "lab.md"])


def split_fm(text):
    if text.startswith("---"):
        m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?", text, re.S)
        if m:
            return m.group(1), text[m.end():]
    return None, text


def parse_fm(raw):
    d = {}
    if not raw:
        return d
    for line in raw.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def yaml_val(v):
    s = str(v)
    if s in ("true", "false") or re.fullmatch(r"-?\d+", s) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    if s.startswith('"') or s.startswith("["):
        return s
    return '"%s"' % s.replace('"', '\\"')


def dump_fm(d):
    order = ["title", "sub", "vol", "order", "book", "date", "desc", "tags",
             "nav_prev", "nav_prev_title", "nav_next", "nav_next_title"]
    lines = ["---"]
    for k in order:
        if k in d and d[k] not in (None, ""):
            lines.append("%s: %s" % (k, yaml_val(d[k])))
    lines.append("---")
    return "\n".join(lines)


def conv_links(text):
    # README.md：导航里的「总目录」指向章节表，其余指向「怎么读这本书」
    def readme(m):
        label = m.group(1)
        if "总目录" in label or "全书目录" in label:
            return "[%s]({{ '/catalog.html' | relative_url }})" % label
        return "[%s](README.html)" % label
    text = re.sub(r"\[([^\]]*)\]\(README\.md\)", readme, text)
    text = re.sub(r"\]\(([A-Za-z0-9_\-\.]+)\.md(?=[#\)])", lambda m: "](%s.html" % m.group(1), text)
    return text


def main():
    files = {}
    for name in sorted(os.listdir(SRC)):
        if not name.endswith(".md"):
            continue
        p = os.path.join(SRC, name)
        text = open(p, encoding="utf-8").read()
        fm_raw, body = split_fm(text)
        fm = parse_fm(fm_raw)
        files[name] = fm

    # nav 链
    for i, name in enumerate(CHAIN):
        if name not in files:
            continue
        fm = files[name]
        prev = CHAIN[i - 1] if i > 0 else None
        nxt = CHAIN[i + 1] if i + 1 < len(CHAIN) else None
        fm.pop("nav_prev", None); fm.pop("nav_prev_title", None)
        fm.pop("nav_next", None); fm.pop("nav_next_title", None)
        if prev:
            fm["nav_prev"] = "/office-kernel/%s.html" % prev[:-3]
            fm["nav_prev_title"] = files[prev].get("title", prev)
        if nxt:
            fm["nav_next"] = "/office-kernel/%s.html" % nxt[:-3]
            fm["nav_next_title"] = files[nxt].get("title", nxt)

    changed = 0
    for name in sorted(os.listdir(SRC)):
        if not name.endswith(".md"):
            continue
        p = os.path.join(SRC, name)
        raw = open(p, encoding="utf-8").read()
        fm_raw, body = split_fm(raw)
        fm = files[name]

        if not fm_raw:
            spec = SPEC.get(name)
            if not spec:
                print("skip (no fm, no spec):", name)
                continue
            fm = dict(spec)
            fm["book"] = "true"
            fm["date"] = DATE
            fm["tags"] = TAGS
        else:
            fm.setdefault("book", "false" if name in ("README.md", "OUTLINE.md") else "true")
            if name in SPEC:
                for k in ("vol", "order", "sub"):
                    fm[k] = SPEC[name][k]

        if name in CHAIN:
            fm["book"] = "true"

        body = conv_links(body)
        body = body.replace(QR, "")
        new = dump_fm(fm) + "\n\n" + QR + "\n\n" + body.lstrip("\n")
        new = re.sub(r"\n{4,}", "\n\n\n", new)
        open(p, "w", encoding="utf-8", newline="").write(new)
        changed += 1
    print("rewritten:", changed)


if __name__ == "__main__":
    main()
