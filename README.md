# penpilot

《手搓 Office 内核》——从字节到像素，用 Go 实现一个能打开、能排版、能编辑、能回写的文档引擎。

在线阅读：<https://jilieryuyi.github.io/penpilot/>

## 结构

```
_config.yml            站点配置（url / baseurl / office-kernel 默认套 chapter 布局）
_layouts/              default / home / chapter 三套布局
_includes/qr.html      扫码卡片（全站唯一模板）
assets/css/style.css   全站样式
resources/wechat.png   二维码图片
index.md               首页（按上/中/下卷分组的章节卡片）
catalog.md             章节表（Liquid 自动生成）
about.md / 404.md      关于页与 404 页
office-kernel/         正文：README（怎么读）· OUTLINE（总大纲）· part00–part13 · appendix
```

## 本地预览

```bash
gem install jekyll jekyll-feed jekyll-sitemap
jekyll serve --baseurl ""
```

打开 <http://127.0.0.1:4000/> 即可。

## 说明

正文只有 Markdown，页面上的卡片、导航、章节表都由 front matter 汇总生成；加一篇只需补 front matter 和首行二维码。
