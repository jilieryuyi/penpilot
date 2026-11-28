import pathlib
for p in pathlib.Path('.').rglob('*.md'):
    if '_site' in str(p): continue
    t = p.read_text(encoding='utf-8'); o = t
    t = t.replace('问题记录', '开发案例')
    t = t.replace('事故 ', '案例 ')
    t = t.replace('事故解剖', '案例复盘')
    if t != o:
        p.write_text(t, encoding='utf-8', newline='\n'); print('ok', p.name)
