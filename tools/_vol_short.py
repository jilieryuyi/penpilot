import pathlib, re
SHORT = {
 "第一卷 · 文档世界与基础原理": "第一卷 · 基础原理",
 "第二卷 · 文档格式解析": "第二卷 · 格式解析",
 "第三卷 · 统一文档模型与格式转换": "第三卷 · 统一模型",
 "第四卷 · 排版与渲染引擎": "第四卷 · 排版渲染",
 "第五卷 · 编辑、回写与工程质量": "第五卷 · 编辑与质量",
 "第六卷 · AI 原生文档内核": "第六卷 · AI 内核",
 "附录": "附录",
}
for p in pathlib.Path('office-kernel').glob('*.md'):
    t = p.read_text(encoding='utf-8')
    m = re.search(r'^vol: "(.+)"$', t, re.M)
    if not m or m.group(1) not in SHORT:
        continue
    short = SHORT[m.group(1)]
    if re.search(r'^vol_short:', t, re.M):
        t = re.sub(r'^vol_short: .*$', 'vol_short: "%s"' % short, t, count=1, flags=re.M)
    else:
        t = t[:m.end()] + '\nvol_short: "%s"' % short + t[m.end():]
    p.write_text(t, encoding='utf-8', newline='\n')
print('ok')
