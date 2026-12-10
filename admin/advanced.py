"""Advanced administration routes; all writes share the publication lock."""
import difflib, posixpath, re, json, os, subprocess, tempfile
from pathlib import Path
from flask import request, session, jsonify, abort, send_from_directory
from werkzeug.security import generate_password_hash

def register(m):
 app=m.app
 def admin():
  if session.get('role')!='admin': abort(403)
 def idle(c):
  if c.execute('SELECT 1 FROM pending').fetchone(): raise ValueError('请先处理待发布任务')
 def files(sha): return set(m.git('ls-tree','-r','--name-only',sha,'source').splitlines())
 def stage(c,p,data,sha):
  m.pathcheck(p)
  if data is not None and p.endswith('.rst'): m.safe_rst(data)
  old=c.execute('SELECT base FROM drafts WHERE path=?',(p,)).fetchone()
  c.execute('INSERT OR REPLACE INTO drafts VALUES(?,?,?,?)',(p,data or b'',old['base'] if old else m.digest(m.blob(sha,p)),int(data is None)))
 def effective(sha):
  d={p:m.blob(sha,p) for p in files(sha)}
  for r in m.drafts():
   if r['deleted']: d.pop(r['path'],None)
   else: d[r['path']]=r['data']
  return d
 @app.post('/api/move')
 def move():
  j=request.json; a=m.pathcheck(j['from']); b=m.pathcheck(j['to'])
  if a==b or Path(a).suffix!=Path(b).suffix: raise ValueError('目标路径或类型无效')
  with m.lock(),m.db() as c:
   idle(c); sha=m.current(); d=effective(sha)
   if a not in d or b in d: raise ValueError('源不存在或目标已存在')
   stage(c,a,None,sha); stage(c,b,d[a],sha)
   changed=[]
   for p,data in d.items():
    if not p.endswith('.rst'): continue
    dest=b if p==a else p
    s=data.decode(); old=s
    # Rewrite explicit doc links, toctree entries, and relative asset directives.
    def rewrite(target):
     if '://' in target or target.startswith('#'): return target
     absolute=target.startswith('/'); ext=Path(target).suffix
     resolved=posixpath.normpath(posixpath.join('source' if absolute else posixpath.dirname(p),target.lstrip('/')))
     match=resolved if resolved in d else resolved+'.rst'
     if match not in d: return target
     new=b if match==a else match
     if new==match and p==dest: return target
     if not ext and new.endswith('.rst'): new=new[:-4]
     return '/'+posixpath.relpath(new,'source') if absolute else posixpath.relpath(new,posixpath.dirname(dest))
    s=re.sub(r'(:doc:`(?:[^`<>]+<)?)([^`<>]+)(>?`)',lambda x:x[1]+rewrite(x[2].strip())+x[3],s)
    s=re.sub(r'(?m)^(\s*\.\. (?:image|figure|download|include|literalinclude)::\s*)(\S+)',lambda x:x[1]+rewrite(x[2]),s)
    lines=s.splitlines(True); active=False
    for i,line in enumerate(lines):
     if re.match(r'^\s*\.\. toctree::',line): active=True; continue
     if active and line.strip() and not line[0].isspace(): active=False
     if active and line.strip() and not line.strip().startswith(':'):
      v=line.strip(); mat=re.fullmatch(r'(.*<)([^>]+)(>)',v); new=mat[1]+rewrite(mat[2])+mat[3] if mat else rewrite(v)
      lines[i]=line[:len(line)-len(line.lstrip())]+new+('\n' if line.endswith('\n') else '')
    s=''.join(lines)
    if s!=old: stage(c,dest,s.encode(),sha); changed.append(dest)
  m.log(session['user'],'移动',a+' → '+b); return jsonify(changed=changed)
 @app.get('/api/diff')
 def diff():
  p=m.pathcheck(request.args['path']); sha=m.current(); r=next((r for r in m.drafts() if r['path']==p),None)
  old=m.blob(sha,p) or b''; new=(b'' if r['deleted'] else r['data']) if r else old
  return jsonify(text=''.join(difflib.unified_diff(old.decode(errors='replace').splitlines(True),new.decode(errors='replace').splitlines(True),'published','draft')))
 @app.get('/api/conflicts')
 def conflicts():
  with m.lock():
   sha=m.remote(); return jsonify(sha=sha,items=[dict(path=r['path'],local=r['data'].decode(errors='replace'),remote=(m.blob(sha,r['path']) or b'').decode(errors='replace'),deleted=bool(r['deleted'])) for r in m.drafts() if m.digest(m.blob(sha,r['path']))!=r['base']])
 @app.post('/api/resolve')
 def resolve():
  j=request.json; p=m.pathcheck(j['path'])
  with m.lock(),m.db() as c:
   idle(c); sha=m.remote()
   if sha!=j['sha']: raise ValueError('远程已变化，请重新检查')
   if j['choice']=='remote': c.execute('DELETE FROM drafts WHERE path=?',(p,))
   elif j['choice'] in ('local','merge'):
    r=c.execute('SELECT * FROM drafts WHERE path=?',(p,)).fetchone()
    if not r: raise ValueError('草稿不存在')
    data=j['text'].encode() if j['choice']=='merge' else r['data']; deleted=r['deleted'] if j['choice']=='local' else 0
    if p.endswith('.rst') and not deleted: m.safe_rst(data)
    c.execute('UPDATE drafts SET base=?,data=?,deleted=? WHERE path=?',(m.digest(m.blob(sha,p)),data,deleted,p))
   else: raise ValueError('无效选择')
  return jsonify(ok=True)
 def revision(s):
  if not re.fullmatch('[0-9a-f]{7,40}',s): raise ValueError('无效提交')
  sha=m.git('rev-parse',s+'^{commit}')
  m.git('merge-base','--is-ancestor',sha,m.current()); return sha
 @app.post('/api/rollback')
 def rollback():
  admin()
  with m.lock(),m.db() as c:
   idle(c)
   if m.drafts(): raise ValueError('请先处理现有草稿')
   sha=m.current(); target=revision(request.json['sha'])
   for p in files(sha)|files(target):
    a=m.blob(sha,p); b=m.blob(target,p)
    if a!=b: stage(c,p,b,sha)
  return jsonify(ok=True)
 @app.route('/api/versions',methods=['GET','POST'])
 def versions():
  root=m.STATE/'versions'; root.mkdir(exist_ok=True)
  if request.method=='POST':
   admin(); j=request.json; name=j['name']
   if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',name): raise ValueError('版本名无效')
   with m.lock():
    sha=revision(j['sha']); dest=root/name
    if dest.exists(): raise ValueError('版本已存在')
    with m.workspace(sha) as p, tempfile.TemporaryDirectory(dir=root) as tmp:
     out=Path(tmp)/'html'; m.build(p,out); out.rename(dest)
    m.log(session['user'],'版本发布',name+' '+sha)
  return jsonify(items=sorted(p.name for p in root.iterdir() if p.is_dir() and not p.name.startswith('tmp')))
 @app.get('/versions/<name>/<path:p>')
 def version_site(name,p):
  if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',name): abort(404)
  return send_from_directory(m.STATE/'versions'/name,p)
 @app.route('/api/users',methods=['GET','POST'])
 def users():
  admin()
  with m.lock(),m.db() as c:
   if request.method=='POST':
    j=request.json; name=j['name']; role=j.get('role'); password=j.get('password','')
    if not re.fullmatch(r'[\w.-]{1,64}',name): raise ValueError('用户名无效')
    if name==session['user']: raise ValueError('不能通过此界面修改当前账号')
    if j.get('delete'): c.execute('DELETE FROM users WHERE name=?',(name,))
    elif role in ('admin','editor','viewer') and len(password)>=12: c.execute('INSERT OR REPLACE INTO users VALUES(?,?,?)',(name,generate_password_hash(password),role))
    else: raise ValueError('角色无效或密码不足12字符')
    m.log(session['user'],'用户管理',name) if False else None
   items=[dict(r) for r in c.execute('SELECT name,role FROM users')]
  if request.method=='POST': m.log(session['user'],'用户管理',name)
  return jsonify(items=items)
 @app.post('/api/pr')
 def pr():
  admin(); j=request.json
  # gh uses separately configured credentials; never accept tokens through web UI.
  with m.lock(),m.db() as c:
   idle(c); sha=m.remote(); rows=m.drafts()
   if not rows: raise ValueError('没有草稿')
   branch='docs/review-'+__import__('secrets').token_hex(8)
   with m.workspace(sha) as p:
    m.apply(p,sha,rows)
    with tempfile.TemporaryDirectory(dir=m.STATE) as d: m.build(p,Path(d)/'html')
    m.git('add','-A','--','source',cwd=p); m.git('-c','user.name=CubeBraid Docs','-c','user.email=docs-bot@localhost','commit','-m','docs: '+j.get('title','文档更新')[:180],cwd=p)
    m.git('push','origin','HEAD:refs/heads/'+branch,cwd=p)
    url=m.run('gh','pr','create','--base',m.BRANCH,'--head',branch,'--title',j.get('title','文档更新')[:180],'--body','CubeBraid 文档后台提交，请在 GitHub 审核。',cwd=m.ROOT)
  m.log(session['user'],'创建PR',url); return jsonify(url=url,branch=branch)
