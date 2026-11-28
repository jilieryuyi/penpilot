---
layout: default
---
{%- assign books = site.pages | where_exp: "p", "p.book == true" | sort: "order" -%}
{%- comment -%} 统计只从 vol 字段派生：带「卷」的算正文章，附录另计，前言不计入章数 {%- endcomment -%}
{%- assign chapters = books | where_exp: "p", "p.vol contains '卷'" -%}
{%- assign appendix = books | where_exp: "p", "p.vol contains '附录'" -%}
{%- assign vols = chapters | group_by: "vol" -%}

<section class="hero cover">
  <div class="hero-main">
    <p class="series">{{ site.series }}</p>
    <h1>{{ site.title }}</h1>
    <p class="subtitle">{{ site.subtitle }}</p>
    <p class="tagline">{{ site.tagline }}</p>
    <div class="stats">
      <span><strong>{{ chapters.size }}</strong> 章 · <strong>{{ vols.size }}</strong> 卷</span>
      <span>心智模型 8 · 事故解剖 9</span>
      <span>附录 A–G · 持续更新中</span>
    </div>
  </div>
  <figure class="cover-art">
    <a href="{{ '/assets/img/cover.png' | relative_url }}" target="_blank" rel="noopener">
      <img class="cover-img"
           src="{{ '/assets/img/cover.png' | relative_url }}"
           width="1024" height="1536"
           alt="《{{ site.title }}》封面：{{ site.subtitle }}">
    </a>
  </figure>
</section>

<div class="prose overview">
  <h2>这本书讲什么</h2>
  <p>文档处理是现代软件里看似普通、实际极其复杂的一项基础能力。打开一个 Word 文件，要识别容器、解析内部 XML、还原样式与段落结构；把它准确画到屏幕上，还要处理字体度量、字符断行、段落布局、表格排版、分页与图形渲染；要再支持编辑保存，则必须解决结构寻址、格式保真、局部修改、事务回滚与文件重写。</p>
  <p>本书从文件最底层的字节结构出发，围绕五个问题展开：<strong>如何读懂文档</strong>（ZIP、OLE2、OOXML、PDF、电子书与其他常见格式）、<strong>如何统一文档</strong>（统一文档模型与格式间的语义映射）、<strong>如何准确呈现</strong>（字体、断行、布局、分页）、<strong>如何真正编辑</strong>（结构化编辑、回写、Diff 与保真验证）、<strong>如何让 AI 安全地操作文档</strong>（确定性内核与概率性模型的协作）。</p>
  <p>本书不满足于介绍格式“是什么”，而是回答“怎么从零建起一套能理解、能呈现、能编辑、能保存、能验证的系统”。每条结论背后都有代码、测试，或一次真实的“打不开”事故。</p>

  <h2>技术路线图</h2>
  <p class="muted">六卷不是并列的六个专题，而是一条逐层加深的工程链路：先建立字节与格式认知，再逐个格式打通解析，随后收敛到统一模型并向上生长出排版与渲染，接着闭合编辑回写与保真验证，最后交付给 AI 协作，并以一场架构与性能复盘收束全书。</p>
  <div class="roadmap">
    <div class="rm-step"><span class="rm-no">第一卷</span><strong>文档世界与基础原理</strong><em>字节 · 容器 · 编码 · 度量</em></div>
    <div class="rm-step"><span class="rm-no">第二卷</span><strong>文档格式解析</strong><em>OOXML / 旧二进制 / PDF / 电子书 / 图元 / 轻文本</em></div>
    <div class="rm-step"><span class="rm-no">第三卷</span><strong>统一模型与排版渲染</strong><em>AST · IR · 寻址 · 字体 · 断行 · 分页 · Display list</em></div>
    <div class="rm-step"><span class="rm-no">第四卷</span><strong>编辑、回写与工程质量</strong><em>事务 · 回写 · 保真 · 测试 · 宿主</em></div>
    <div class="rm-step"><span class="rm-no">第五卷</span><strong>AI 原生文档内核</strong><em>地址 · 工具 · 回环 · 审计</em></div>
    <div class="rm-step"><span class="rm-no">第六卷</span><strong>架构演进与性能硬仗</strong><em>运行形态 · 增量 · 内存 · 基线</em></div>
  </div>

  <h2>三条阅读路线</h2>
  <p>不同背景的读者不必从头读到尾，按目标选一条即可。</p>
  <ul class="routes">
    <li><strong>初学者路线（先建立认知）</strong>：第一章 导读 → 第二章 格式全景（2.5 格式身份证表）→ 第三章 通用地基 → 选一族格式读到“能拆开”。目标是看见一个文件就知道它由什么构成、难点在哪。</li>
    <li><strong>开发者路线（要动手实现）</strong>：第二卷任选目标格式 → 第十章 统一模型 → 第十一章 排版 → 第十二章 渲染 → 第十三章 编辑与回写。目标是跑通“读入 → 建模 → 修改 → 校验 → 写回 → 再打开”。</li>
    <li><strong>架构师路线（要设计系统）</strong>：第十章（真源与派生物的分层）→ 第十一章（排版流水线与代价）→ 第十二章（渲染后端差异）→ 第十三章（编辑与回写边界）→ 第十四章（质量体系）→ 第五卷（AI 协作的契约与安全）→ 第六卷（运行形态与性能战役）。目标是判断“这套架构能做什么、不能做什么、代价是什么”。</li>
  </ul>

  <h2>读者基础要求</h2>
  <ul>
    <li>具备基本编程能力；<strong>熟悉 Go 更容易跟上代码</strong>，但原理章节不依赖语言。</li>
    <li>具备 XML、数据结构与算法的基本知识；了解 ZIP 与二进制读写会有帮助。</li>
    <li><strong>不要求</strong>预先熟悉 Office 文件的内部结构，也不要求用过本书的参考实现。</li>
  </ul>

  <h2>六卷导读</h2>
  <table class="vol-table">
    <thead><tr><th>卷</th><th>解决的问题</th><th>篇幅</th></tr></thead>
    <tbody>
      <tr><td><strong>第一卷 · 文档世界与基础原理</strong></td><td>文档为什么难：形态、容器、编码、度量与判定顺序</td><td>3 章</td></tr>
      <tr><td><strong>第二卷 · 文档格式解析</strong></td><td>逐族打通：OOXML、旧二进制、PDF、电子书、图元、轻文本</td><td>6 章</td></tr>
      <tr><td><strong>第三卷 · 统一模型与排版渲染</strong></td><td>只留一份语义真源，再把它排成几何与像素</td><td>3 章</td></tr>
      <tr><td><strong>第四卷 · 编辑、回写与工程质量</strong></td><td>改得动、改得准、证明没改错：事务、保真、测试与宿主</td><td>2 章</td></tr>
      <tr><td><strong>第五卷 · AI 原生文档内核</strong></td><td>让概率性模型安全操作确定性内核：地址、工具、回环</td><td>3 章</td></tr>
      <tr><td><strong>第六卷 · 架构演进与性能硬仗</strong></td><td>复盘卷：运行形态、大文档流水线、增量重算与性能战役</td><td>1 章</td></tr>
      <tr><td><strong>附录 A–G</strong></td><td>速查与实验：术语、踩坑、包结构、实验台、规范索引</td><td>3 篇</td></tr>
    </tbody>
  </table>

  <p class="muted">完整目录见左侧树或 <a href="{{ '/catalog.html' | relative_url }}">章节表</a>；阅读方法与术语约定见 <a href="{{ '/office-kernel/README.html' | relative_url }}">怎么读这本书</a>；出版版目标目录与当前进度对照见 <a href="{{ '/office-kernel/OUTLINE.html' | relative_url }}">全书大纲</a>。</p>

  <h2 id="resources">作者与资源</h2>
  <p>本书署名<strong>黄药师</strong>。参考实现与实验文件随书仓库发布，网页内容持续更新；正式出版版本（PDF / EPUB）另行制作。</p>
</div>

<div class="about-author">
  {% include qr.html %}
</div>
