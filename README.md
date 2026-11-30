# penpilot

[简体中文](README.md) | [English](README.en.md)

《文档引擎：从文件解析到排版渲染与智能编辑》——以 Go 语言实现文档解析、版面计算、结构化编辑与文件回写等核心功能。在线阅读版由 GitHub Pages 发布，正文与配套资料均维护在本仓库中。

- **中文在线版：** <https://jilieryuyi.github.io/penpilot/>
- **English edition:** <https://jilieryuyi.github.io/penpilot/en/>

## 内核功能总览

正文侧重介绍内核的设计与实现。若需快速了解当前支持的文件格式、各格式的处理能力、导出目标及写回限制，可参阅独立的能力说明：

- **中文版本：** [PenPilot 内核功能总览](penpilot-kernel-capabilities.md)
- **English version:** [PenPilot Kernel Capabilities](penpilot-kernel-capabilities.en.md)

能力说明涵盖格式支持矩阵、四种文档世界、能力等级、操作原子、格式专属处理路径、写回与另存为、产品接入形态、AI 文档操作、排版渲染，以及已知限制。具体能力以对应代码实现和测试结果为准。

## 仓库结构

```
_config.yml            站点配置（url / baseurl / 默认布局）
_layouts/              default / home / chapter 三套布局
_includes/             共享页面组件与导航
_data/                 站点数据与目录索引
assets/css/style.css   全站样式
assets/js/reader.js    阅读器导航、小节锚点与搜索
resources/             站点资源
index.md               中文站点首页
catalog.md             中文目录
about.md / 404.md      关于页与 404 页
office-kernel/         中文正文与配套资料
en/                    英文站点页面与译稿
  index.md             英文站点首页
  catalog.md           英文目录
  office-kernel/       英文正文与配套资料
penpilot-kernel-capabilities.md      中文内核能力说明
penpilot-kernel-capabilities.en.md   英文内核能力说明
tools/gen_toc.py       生成侧栏小节索引
```

> 新增或调整章节后，运行 `jekyll build && python tools/gen_toc.py && jekyll build`，重新生成侧栏二级小节索引并检查构建结果。

## 本地预览

安装 Jekyll 及所需插件：

```bash
gem install jekyll jekyll-feed jekyll-sitemap
jekyll serve --baseurl ""
```

打开 <http://127.0.0.1:4000/> 即可。

## 内容维护

正文采用 Markdown 编写。页面导航、章节目录及相关索引由 Jekyll 根据页面元数据生成。新增或调整章节时，应遵循对应语言版本的 front matter 字段和正文模板，并同步检查目录、导航元数据及交叉引用。

中英文正文分别维护在 `office-kernel/` 和 `en/office-kernel/`。修改任一语言版本后，应检查另一版本中的对应内容，确保术语、章节结构和技术结论保持一致。

## 联系作者

如需反馈内容问题、讨论文档格式相关技术，或获取本书更新信息，可通过以下方式联系作者：

<img src="https://jilieryuyi.github.io/penpilot/resources/wechat.png" alt="微信二维码" width="180">

微信扫码联系作者
