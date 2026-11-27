---
layout: chapter
title: "章节表"
date: 2026-11-27
permalink: /catalog.html
---

<div class="qr-float">{% include qr.html %}</div>


# 章节表

{%- assign books = site.pages | where_exp: "p", "p.book" | sort: "order" %}
全部 {{ books.size }} 篇，按部次排列；每篇开头有「前置」、结尾有「相关」。

<table>
  <thead>
    <tr><th>部次</th><th>标题</th><th>主题</th><th>卷</th></tr>
  </thead>
  <tbody>
    {%- for b in books %}
    <tr>
      <td>{{ b.sub }}</td>
      <td><a href="{{ b.url | relative_url }}">{{ b.title }}</a></td>
      <td>{{ b.desc }}</td>
      <td>{{ b.vol }}</td>
    </tr>
    {%- endfor %}
  </tbody>
</table>

## 另外两份文档

- [怎么读这本书]({{ '/office-kernel/README.html' | relative_url }})：阅读路线、全书链接地图、三根轴
- [总大纲]({{ '/office-kernel/OUTLINE.html' | relative_url }})：写作顺序与规模
