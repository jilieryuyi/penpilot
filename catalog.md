---
layout: chapter
title: "目录"
date: 2026-11-27
permalink: /catalog.html
---

# 目录

{%- assign books = site.pages | where_exp: "p", "p.book == true" | sort: "order" %}
{%- assign chapters = books | where_exp: "p", "p.vol contains '卷'" %}
{%- assign vols = chapters | group_by: "vol" %}
{%- comment -%} 口径真源是 _data/book.yml；下面这句用它，不自己拼数字 {%- endcomment -%}
{%- assign book = site.data.book.now -%}

全书共 {{ book.chapters }} 章，分 {{ book.volumes }} 卷；正文之外，另设核心概念专题 {{ book.mental_models }} 项、故障案例分析 {{ book.postmortems }} 例，以及{{ book.labels.appendix }}（{{ book.appendix_pages }} 篇、{{ book.appendix_sections }} 节）。各章列明学习重点、前置知识与章节索引，读者可根据知识基础和阅读目标安排阅读顺序。

{%- for v in vols %}
## {{ v.name }} · {{ v.items.size }} {% if v.name contains "卷" %}章{% else %}篇{% endif %}

<table class="vol-map">
  <thead>
    <tr><th>章次</th><th>标题</th><th>难度</th><th>本章重点</th></tr>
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

## 附带说明文档

- [阅读说明]({{ '/office-kernel/README.html' | relative_url }})：阅读路线、术语统一表、写作规范
- [全书大纲]({{ '/office-kernel/OUTLINE.html' | relative_url }})：顶部双分区（现状 / 出版目标）与逐条缺口
- [附录 H 参考文献与技术规范]({{ '/office-kernel/references.html' | relative_url }})：每条结论对应的标准、源码与实验出处
