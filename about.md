---
layout: chapter
title: "关于本站"
date: 2026-11-27
permalink: /about.html
---

<div class="qr-float">{% include qr.html %}</div>


# 关于本书

《文档引擎：从文件解析到排版渲染与智能编辑》的在线阅读版，用 **GitHub Pages + Jekyll** 生成，没有后端，内容全部来自仓库中的 Markdown。

## 内容结构

- 正文在 `office-kernel/` 下，一篇一部（`part00-intro.md` … `part13-methodology.md`），外加附录
- 每篇开头是 front matter（`title` / `sub` / `vol` / `order`），页面右侧为「联系作者」二维码卡片，章末自动接上一部 / 下一部
- 章内交叉引用统一锚在 `#ch-x-y`，改标题不会断链

## 怎么加新的一章

1. 在 `office-kernel/` 新建 `part14-xxx.md`
2. 文件头写：

```yaml
---
title: "第 14 部 某某"
sub: "14"
vol: "下卷"
order: 14
date: 2026-11-26
desc: "一句话概括这一部解决什么问题。"
nav_prev: "/office-kernel/part13-methodology.html"
nav_prev_title: "第 13 部 方法论"
---
```

3. 首行加 `<div class="qr-float">{% include qr.html %}</div>`，正文照现有体例（问题 / 数据结构 / 算法 / 陷阱与验证）
4. 提交仓库，GitHub Pages 自动构建

## 说明

本站只做在线阅读与检索，内容版权归作者所有，仅供查阅与学习。
