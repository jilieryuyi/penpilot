---
layout: chapter
title: "关于本站"
date: 2026-11-27
permalink: /about.html
---

<div class="qr-float">{% include qr.html %}</div>


# 关于本书

本网站为《文档引擎：从文件解析到排版渲染与智能编辑》的在线阅读版本，使用 **GitHub Pages 与 Jekyll** 构建。正文以 Markdown 文件形式维护，网站根据页面元数据生成章节导航、目录及相关索引。

## 网站内容结构

- 正文在 `office-kernel/` 下，一篇一部（`part00-intro.md` … `part13-methodology.md`），外加附录
- 每篇开头是 front matter（`title` / `sub` / `vol` / `order`），页面右侧为「联系作者」二维码卡片，章末自动接上一部 / 下一部
- 章内交叉引用统一锚在 `#ch-x-y`，改标题不会断链

## 章节维护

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

3. 按现有章节体例组织正文，并补充必要的规范依据、数据结构、算法说明、实现细节与验证方法；页面联系信息按站点模板统一处理。
4. 提交仓库，GitHub Pages 自动构建

## 版权说明

本站用于本书内容的在线阅读与检索。除另有说明外，网站所载文字、图表及其他内容的版权归作者所有。未经许可，不得以营利为目的转载或使用。
