# -*- coding: utf-8 -*-
import pathlib

p = pathlib.Path('office-kernel/README.md')
t = p.read_text(encoding='utf-8')
old = '''结构图只讲一件事：一张图对应一个「不画出来讲不清」的环节，配色有固定语义'''
new = '''**另有 3 张流程图直接以 mermaid 源码内嵌在正文**（第二章家族树、第十章三层关系、附录 C 嗅探决策树）。
GitHub 原生渲染 mermaid；本站则在浏览器端按需加载 `assets/js/mermaid.min.js` 渲染，只有含图表的页面才会下载这个运行时，
单图语法出错或脚本加载失败时自动降级为可读的源码块（不会出现空白）。

mermaid 块按「跨渲染器最小公共集」写，避免各端版本差异：只写 `graph LR/TD`、节点标签用引号包裹（含 `<br/>` 也放在引号内）、
样式只给 `fill` / `stroke`，值里不带空格（`stroke-dasharray` 这类多值属性不用）；不写 `%%{init}%%` 指令。

结构图只讲一件事：一张图对应一个「不画出来讲不清」的环节，配色有固定语义'''
assert old in t
p.write_text(t.replace(old, new, 1), encoding='utf-8', newline='\n')
print('README 已补 mermaid 说明')
