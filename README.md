# penpilot

[简体中文](README.md) | [English](README.en.md)
《文档引擎：从文件解析到排版渲染与智能编辑》——以 Go 语言实现文档解析、版面计算、结构化编辑与文件回写等核心功能。在线阅读版由 GitHub Pages 发布，正文与配套资料均维护在本仓库中。

在线阅读：<https://jilieryuyi.github.io/penpilot/>

## 内核功能总览

正文讲「怎么实现」；如果只想先知道「这套内核能打开哪些格式、每个格式能做哪些操作、能导出什么、能改到什么程度」，请看单独整理的一份清单：

**→ [PenPilot 内核功能总览](https://github.com/jilieryuyi/penpilot/blob/main/penpilot-kernel-capabilities.md)**（[本地文件](penpilot-kernel-capabilities.md)）

包含：格式覆盖总表、四种文档世界与四档能力、十三个操作原子与结构化拒绝码、通用内核能力、分族功能场景、另存为与写回矩阵、编辑能力场景、八种产品形态、AI 原生编辑、排版渲染内核、工程保障，以及明确的边界与限制清单。

## 仓库结构

```
_config.yml            站点配置（url / baseurl / office-kernel 默认套 chapter 布局）
_layouts/              default / home / chapter 三套布局
_includes/qr.html      扫码卡片（全站唯一模板）
_includes/sidebar.html 左侧树形导航（一级章节 + 二级小节 + 快捷搜索）
_data/toc.json         各章二级小节索引（tools/gen_toc.py 生成）
assets/css/style.css   全站样式
assets/js/reader.js    左侧点击就地换页、小节锚点、目录搜索
resources/wechat.png   二维码图片
index.md               首页（按上/中/下卷分组的章节卡片）
catalog.md             目录（Liquid 自动生成）
about.md / 404.md      关于页与 404 页
office-kernel/         正文：README（怎么读）· OUTLINE（总大纲）· part00–part13 · appendix
penpilot-kernel-capabilities.md  内核功能总览（格式覆盖 / 能力档位 / 另存与写回 / 场景清单）
```

> 新增或调整章节后，跑一次 `jekyll build && python tools/gen_toc.py && jekyll build`，左侧目录的二级小节会自动更新。

## 本地预览

```bash
gem install jekyll jekyll-feed jekyll-sitemap
jekyll serve --baseurl ""
```

打开 <http://127.0.0.1:4000/> 即可。

## 内容维护

正文采用 Markdown 编写。页面导航、章节目录及相关索引由 Jekyll 根据页面元数据生成。新增章节时，应按现有 front matter 字段和正文模板补充内容，并同步检查目录与交叉引用。

## 联系作者

如需反馈内容问题、讨论文档格式相关技术，或获取本书更新信息，可通过以下方式联系作者：

<img src="https://jilieryuyi.github.io/penpilot/resources/wechat.png" alt="微信二维码" width="180">

微信扫码联系作者
