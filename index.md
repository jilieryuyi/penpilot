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
    <p class="tagline">{{ site.tagline }}</p>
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
  <p>文档文件并不是简单的文本和图片集合。Word、Excel、PowerPoint 和 PDF 使用不同的文件结构、对象模型和排版规则。要正确读取一个文件，需要理解它的容器、编码、内部对象及其相互关系；要在屏幕上准确显示，还需要处理字体、文本整形、断行、分页和图形绘制；如果允许用户修改内容并保存，则还要考虑格式保留、对象关系、结构重写和修改验证。</p>
  <p>本书介绍这些工作的实现方法。内容从 ZIP、OLE2、XML 等基础结构开始，逐步讨论 OOXML、PDF、电子书等格式的解析，再介绍统一文档模型、排版、渲染、编辑和文件回写。后半部分讨论文档内核与 AI 工具的协作，以及大文档处理、增量计算和性能优化。</p>
  <p>书中以 Go 语言作为主要实现语言。重要的技术结论尽量对应到规范、源码、测试或实际问题，并说明实现过程中的限制和取舍。</p>

  <h2>阅读说明</h2>
  <p>本书按技术内容分为{{ book.labels.volumes_cn }}，共 {{ book.chapters }} 章。各卷之间有先后关系，但不要求所有读者都按顺序阅读。</p>
  <ul class="vol-list">
    {%- comment -%} 卷名与章数来自 _data/book.yml，正文不再抄写数字 {%- endcomment -%}
    {%- for v in site.data.book.volumes %}
    <li><strong>第{{ v.cn }}卷 · {{ v.name }}</strong>（{{ v.chapters }} 章）{{ v.keys }}</li>
    {%- endfor %}
  </ul>
  <p>如果主要关注某一种文件格式，可以从第二卷相应章节开始；如果准备实现排版或渲染模块，可以重点阅读第四卷；如果需要研究文档编辑和保存，则应结合第五卷阅读。第六卷假设读者已经了解前面的模型与回写流程。</p>
  <p>具备基本编程能力即可阅读；熟悉 Go 更容易跟上代码，但原理部分不依赖具体语言。读者不需要预先熟悉 Office 文件的内部结构。</p>
  <p class="muted">完整目录见左侧树或 <a href="{{ '/catalog.html' | relative_url }}">目录</a>；术语约定与链接总表见 <a href="{{ '/office-kernel/README.html' | relative_url }}">阅读说明</a>；目标目录与当前进度的对照见 <a href="{{ '/office-kernel/OUTLINE.html' | relative_url }}">全书大纲</a>。</p>

  <h2 id="resources">作者与代码</h2>
  <p>本书署名<strong>黄药师</strong>。代码、测试和实验资料随参考实现仓库维护。网站内容会继续修订，正式出版版本将另行整理。</p>
</div>

<div class="about-author">
  {% include qr.html %}
</div>
