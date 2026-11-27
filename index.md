---
layout: default
---
{%- assign books = site.pages | where_exp: "p", "p.book" | sort: "order" -%}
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
  <p>左侧是全书树形目录：<strong>前言《速读与复盘》→ 上卷《格式与解析》→ 中卷《模型与排版》→ 下卷《编辑与产品化》→ 第四卷《AI 原生内核》→ 第五卷《架构与性能硬仗》→ 附录</strong>。
  点任意节点即可在右侧就地切换章节，不整页刷新；每个章节节点还能展开二级小节，顶部搜索框可按章节号或关键词直达。</p>

  <h2>四条阅读路线</h2>
  <ul>
    <li><strong>只想搞清楚“这文件到底是什么”</strong>：第 0 部导读 → 第 1 部格式全景 → 1.5 格式身份证表，然后跳到关心的那一族。</li>
    <li><strong>要动手写解析器</strong>：第 1 部 → 第 2 部通用地基 → 你那一族 → 第 9 部统一文档模型。</li>
    <li><strong>要做“能看”和“能改”</strong>：在上面基础上加第 10 部排版 → 第 11 部渲染 → 第 12 部回写与产品化。</li>
    <li><strong>要把内核交给 Agent</strong>：第 14 部桥接 → 第 15 部原子工具 → 第 16 部事务与 Diff → 第 17 部架构与性能复盘。</li>
  </ul>

  <h2>三根轴：全书共用的坐标系统</h2>
  <table>
    <thead><tr><th>轴</th><th>取值</th><th>决定什么</th></tr></thead>
    <tbody>
      <tr><td>解析深度</td><td>L0 认得 / L1 拆开 / L2 读懂 / L3 写回</td><td>我做到哪一步了</td></tr>
      <tr><td>文档世界</td><td>flow / grid / canvas / fixed</td><td>页从哪来、引擎与能力上限</td></tr>
      <tr><td>能力层级</td><td>只读批注 ⊂ 完全编辑；单元格编辑 与 对象编辑 互不包含</td><td>允许做什么</td></tr>
    </tbody>
  </table>

  <p class="muted">完整目录见左侧树或 <a href="{{ '/catalog.html' | relative_url }}">章节表</a>；
  阅读路线与交叉引用约定见 <a href="{{ '/office-kernel/README.html' | relative_url }}">怎么读这本书</a>。</p>
</div>
