# penpilot

《文档引擎：从文件解析到排版渲染与智能编辑》——用 Go 实现一个能解析、能排版、能编辑、能回写的文档引擎。在线阅读版位于 `books/`。

在线阅读：<https://jilieryuyi.github.io/penpilot/>

## 结构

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
```

> 新增或调整章节后，跑一次 `jekyll build && python tools/gen_toc.py && jekyll build`，左侧目录的二级小节会自动更新。

## 本地预览

```bash
gem install jekyll jekyll-feed jekyll-sitemap
jekyll serve --baseurl ""
```

打开 <http://127.0.0.1:4000/> 即可。

## 说明

正文只有 Markdown，页面上的卡片、导航、目录都由 front matter 汇总生成；加一篇只需补 front matter 和首行二维码。

## 联系作者

有问题、想聊文档格式、或者想要最新版，扫这个码：

<img src="https://jilieryuyi.github.io/penpilot/resources/wechat.png" alt="微信二维码" width="180">

微信扫一扫 · 长按识别 — 联系作者
