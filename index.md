---
layout: default
---
{%- assign books = site.pages | where_exp: "p", "p.book == true" | sort: "order" -%}
<section class="hero">
  <div class="hero-main">
    <h1>{{ site.title }}</h1>
    <p>{{ site.description }}</p>
    <div class="stats">
      <span><strong>{{ books.size }}</strong> 篇</span>
      {%- assign vols = books | group_by: "vol" -%}
      {% for v in vols %}<span>{{ v.name }} <strong>{{ v.items.size }}</strong></span>{% endfor %}
    </div>
  </div>

  {% include qr.html %}
</section>

<div class="prose overview">
  <h2>怎么用这个站点</h2>
  <p>左侧是全书树形目录：<strong>前言《速读与复盘》→ 第一卷《格式与解析》→ 第二卷《模型与排版》→ 第三卷《编辑与产品化》→ 第四卷《AI 原生内核》→ 第五卷《架构与性能硬仗》→ 附录</strong>。
  点任意节点即在右侧就地切换章节（客户端路由，不整页刷新）；章节点可展开二级小节；顶部搜索框支持按章节号（如 <code>11.3</code>）或术语关键词直达对应小节，URL 带小节锚点，可直接分享。</p>

  <h2>四条阅读路线</h2>
  <ul>
    <li><strong>只想搞清楚“这文件到底是什么”</strong>：第一章 导读 → 第二章 格式全景 → 2.5 格式身份证表（魔数、容器、文档世界、难度、能否写回），再跳到关心的那一族。</li>
    <li><strong>要动手写解析器</strong>：第二章（分类与嗅探）→ 第三章（容器、XML 层与单位）→ 目标族 → 第十章 统一中间表示（IR）。</li>
    <li><strong>要做“能看”和“能改”</strong>：在上一条路线之上追加第十一章 排版引擎 → 第十二章 渲染后端 → 第十三章 编辑与产品化；四条链路首尾相接，少一环就只剩「能显示、不能改」。</li>
    <li><strong>要把内核交给 Agent</strong>：第十五章 确定性内核 × 概率性模型（重点是 15.2 不可变寻址）→ 第十六章 原子工具 → 第十七章 事务与 Diff → 第十八章 架构演进与性能。</li>
  </ul>

  <h2>三根轴：全书共用的坐标系统</h2>
  <table>
    <thead><tr><th>轴</th><th>取值</th><th>决定什么</th></tr></thead>
    <tbody>
      <tr><td>解析深度</td><td>L0 认得 / L1 拆开 / L2 读懂 / L3 写回</td><td>这套实现做到哪一步；L1 是「打不开」的分水岭</td></tr>
      <tr><td>文档世界</td><td>flow / grid / canvas / fixed</td><td>页从哪来、引擎与能力上限</td></tr>
      <tr><td>能力层级</td><td>只读批注 ⊂ 完全编辑；单元格编辑 与 对象编辑 互不包含</td><td>允许做什么</td></tr>
    </tbody>
  </table>

  <p class="muted">完整目录见左侧树或 <a href="{{ '/catalog.html' | relative_url }}">章节表</a>；
  阅读路线与交叉引用约定见 <a href="{{ '/office-kernel/README.html' | relative_url }}">怎么读这本书</a>。</p>
</div>
