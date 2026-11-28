---
layout: default
---
{%- comment -%}
  统计数字一律读 _data/book.yml（唯一真源），页面里不现算、不写死。
{%- endcomment -%}
{%- assign book = site.data.book.now -%}

<section class="hero cover">
  <div class="hero-main">
    <h1>{{ site.title }}</h1>
    <p class="subtitle">{{ site.subtitle }}</p>
    <p class="tagline">{{ site.series }}</p>
    <p class="muted">{{ book.labels.stats }}</p>
    <p class="muted pages-note">{{ book.pages }} 篇可读内容：{{ book.labels.pages_breakdown }}</p>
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
  <h2>内容简介</h2>
  <p>文档处理系统涉及文件格式解析、文档结构建模、版面计算、图形渲染以及内容编辑与保存等多个技术领域。不同格式在数据组织、语义表达和布局机制方面存在显著差异。要实现跨格式的文档处理，不仅需要理解各类文件的内部结构，还需要建立统一的文档表示，并解决排版一致性、编辑保真度和数据完整性等工程问题。</p>
  <p>本书以文档处理引擎的设计与实现为主线，系统介绍 ZIP、OLE2、OOXML、PDF、EPUB 等文件格式的内部结构及解析方法，进一步讨论统一文档模型、字体度量、文本断行、段落与表格布局、分页机制和多后端渲染技术。在此基础上，介绍结构化编辑、文档回写、差异比较、事务管理及保真度验证等关键技术。</p>
  <p>在智能文档处理方面，本书重点讨论确定性文档内核与概率性语言模型之间的职责划分，以及结构化寻址、工具调用、事务控制和人机协作等实现机制。</p>
  <p>全书结合实际代码、规范文档、测试用例和工程案例，分析文档处理系统从格式解析到编辑保存的完整技术链路，重点说明关键设计决策、实现约束及其适用边界，为文档引擎、Office 兼容系统及智能文档应用的研发提供技术参考。</p>

  <h2>全书技术体系</h2>
  <p>全书共分为{{ book.labels.volumes_cn }}，按照文档处理系统的技术层次组织内容。从文件容器与数据格式入手，逐步展开格式解析、统一文档模型、排版计算、图形渲染、结构化编辑及文档回写，最后讨论智能模型集成、系统架构演进与性能优化。</p>
  <p>各卷之间具有明确的技术依赖关系：格式解析为统一建模提供基础，文档模型为排版与编辑提供统一的数据表示，渲染与回写构成文档处理的输出链路，事务管理和保真度验证则用于保证系统运行的正确性与可靠性。</p>

  <h2>阅读指南</h2>
  <p>按读者的技术背景与目标，全书提供三条阅读路径：</p>
  <ul class="vol-list">
    <li><strong>基础学习路线</strong>：了解常见文档格式及其数据组织方式，掌握文件容器、编码、结构解析等基础知识。</li>
    <li><strong>系统实现路线</strong>：重点阅读格式解析、统一文档模型、排版渲染和编辑回写相关章节，理解完整的文档处理流程。</li>
    <li><strong>系统设计路线</strong>：重点阅读统一模型、排版架构、质量验证、AI 集成和性能优化相关章节，分析系统设计中的关键约束与技术取舍。</li>
  </ul>

  <h2>读者对象与知识基础</h2>
  <p>本书面向文档处理引擎、Office 兼容系统、电子书阅读器及智能文档应用的研发人员。读者应具备基本编程能力；书中主要实现语言为 Go，但原理部分不依赖具体语言，熟悉 Go 更便于对照代码。读者不需要预先了解 Office 文件的内部结构，相关格式知识会在对应章节中给出。</p>

  <h2>全书结构</h2>
  <ul class="vol-list">
    {%- comment -%} 卷名与章数来自 _data/book.yml，正文不再抄写数字 {% endcomment -%}
    {%- for v in site.data.book.volumes %}
    <li><strong>第{{ v.cn }}卷 · {{ v.name }}</strong>（{{ v.chapters }} 章）{{ v.keys }}</li>
    {%- endfor %}
  </ul>
  <p>完整目录见左侧树或 <a href="{{ '/catalog.html' | relative_url }}">目录</a>；术语规范与链接索引见 <a href="{{ '/office-kernel/README.html' | relative_url }}">阅读说明</a>；目标目录与当前进度的对照见 <a href="{{ '/office-kernel/OUTLINE.html' | relative_url }}">全书大纲</a>。</p>

  <h2 id="resources">作者与配套资源</h2>
  <p>本书署名<strong>黄药师</strong>。参考实现的代码、测试用例与实验资料随项目仓库维护。网站内容会继续修订，正式出版版本将另行整理。</p>
</div>

<div class="about-author">
  {% include qr.html %}
</div>
