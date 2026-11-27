# -*- coding: utf-8 -*-
"""把 md 里的 mermaid 块抽出来做成独立测试页，用于本地渲染验证。"""
import html
import pathlib
import re

root = pathlib.Path(r'D:\code\penpilot\books')
out = pathlib.Path(r'C:\Users\Administrator\AppData\Local\Temp\siteroot\mmd-test.html')

files = ['office-kernel/part09-model.md', 'office-kernel/ch01-format-map.md', 'office-kernel/appendix.md']
blocks = []
for f in files:
    t = (root / f).read_text(encoding='utf-8')
    for m in re.finditer(r'```mermaid\n(.*?)\n```', t, re.S):
        blocks.append((f, m.group(1)))

parts = []
for f, src in blocks:
    parts.append('<h3>' + html.escape(f) + '</h3>')
    parts.append('<div class="mermaid">' + html.escape(src) + '</div>')

page = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>mermaid 渲染验证</title>
<style>body{background:#fbf9f5;font-family:serif;margin:24px}
.mermaid{background:#fff;border:1px solid #e4ddd1;border-radius:10px;padding:16px;margin:16px 0;text-align:center}
h3{color:#8a3b2e;font-size:14px}</style></head><body>
%s
<script src="/penpilot/assets/js/mermaid.min.js"></script>
<script>
mermaid.initialize({startOnLoad:false,theme:'base',securityLevel:'loose',
 flowchart:{htmlLabels:true,curve:'basis',padding:14,useMaxWidth:false},
 themeVariables:{background:'#fbf9f5',primaryColor:'#ffffff',primaryTextColor:'#24201b',
 primaryBorderColor:'#c9bcae',lineColor:'#6b6257',secondaryColor:'#f3e9e2',
 tertiaryColor:'#fbf9f5',edgeLabelBackground:'#fbf9f5',fontSize:'14px'}});
var ok=0,fail=0;
document.querySelectorAll('.mermaid').forEach(function(d,i){
  mermaid.render('t'+i,d.textContent).then(function(r){d.innerHTML=r.svg;ok++;window.__mmd={ok:ok,fail:fail};})
  .catch(function(e){d.textContent='FAIL: '+e.message;fail++;window.__mmd={ok:ok,fail:fail};});
});
</script></body></html>""" % ('\n'.join(parts))

out.write_text(page, encoding='utf-8')
print('blocks:', len(blocks), '->', out)
