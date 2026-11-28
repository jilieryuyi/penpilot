---
layout: chapter
title: "章节表"
date: 2026-11-27
permalink: /catalog.html
---

# 章节表

{%- assign books = site.pages | where_exp: "p", "p.book == true" | sort: "order" %}
{%- assign chapters = books | where_exp: "p", "p.vol contains '卷'" %}
{%- assign appendix = books | where_exp: "p", "p.vol contains '附录'" %}
{%- assign vols = chapters | group_by: "vol" %}

全书共 {{ chapters.size }} 章，分 {{ vols.size }} 卷；另附前言速读与附录 {{ appendix.size }} 篇。每章开篇给出「本章目标」「前置」「相关」三项元数据——前者说明读完能做什么，后两者是同一条机制在别处的出现位置，用于按依赖跳读而非按页码顺序读。

{%- for v in vols %}
## {{ v.name }} · {{ v.items.size }} {% if v.name contains "卷" %}章{% else %}篇{% endif %}

<table class="vol-map">
  <thead>
    <tr><th>章次</th><th>标题</th><th>难度</th><th>读完能做什么</th></tr>
  </thead>
  <tbody>
    {%- for b in v.items %}
    <tr>
      <td>{{ b.sub }}</td>
      <td><a href="{{ b.url | relative_url }}">{{ b.title }}</a><br><span class="muted">{{ b.desc }}</span></td>
      <td>{% if b.level %}<span class="lv lv-{{ b.level }}">{{ b.level }}</span>{% endif %}</td>
      <td>{% if b.goals %}{{ b.goals | first }}{% endif %}</td>
    </tr>
    {%- endfor %}
  </tbody>
</table>
{%- endfor %}

## 另外三份伴读文档

- [怎么读这本书]({{ '/office-kernel/README.html' | relative_url }})：阅读路线、术语统一表、写作规范
- [全书大纲]({{ '/office-kernel/OUTLINE.html' | relative_url }})：出版版目标目录与当前进度对照
- [参考文献与规范清单]({{ '/office-kernel/references.html' | relative_url }})：每条结论对应的标准、源码与实验出处
