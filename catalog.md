---
layout: chapter
title: "章节表"
date: 2026-11-27
permalink: /catalog.html
---

<div class="qr-float">{% include qr.html %}</div>


# 章节表

{%- assign books = site.pages | where_exp: "p", "p.book == true" | sort: "order" %}
共 {{ books.size }} 篇，按章次排列。每章开篇给出「前置」「相关」两条交叉引用——前者是读懂本节的前置依赖，后者是同一条机制在别处的出现位置，用于按依赖跳读而非按页码顺序读。

<table>
  <thead>
    <tr><th>章次</th><th>标题</th><th>主题</th><th>卷</th></tr>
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

## 另外两份伴读文档

- [怎么读这本书]({{ '/office-kernel/README.html' | relative_url }})：阅读路线、全书链接地图、三根轴
- [总大纲]({{ '/office-kernel/OUTLINE.html' | relative_url }})：写作顺序与规模
