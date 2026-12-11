import os, sys, sqlite3, secrets, hashlib, hmac, subprocess, tempfile, shutil, json, time, fcntl, re
from pathlib import Path
from contextlib import contextmanager
from flask import Flask, request, session, abort, jsonify, send_from_directory, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash
ROOT=Path(os.environ.get('DOCS_REPO',Path(__file__).resolve().parents[1])).resolve()
STATE=Path(os.environ.get('DOCS_STATE', '/var/lib/cubebraiddoc')).resolve()
STATE.mkdir(parents=True,exist_ok=True)
BRANCH=os.environ.get('DOCS_BRANCH','main')
if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]*',BRANCH): raise RuntimeError('Invalid branch')
app=Flask(__name__); app.config.update(SECRET_KEY=os.environ.get('DOCS_SECRET'),SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SECURE=os.environ.get('DOCS_HTTPS','1')=='1',SESSION_COOKIE_SAMESITE='Strict',MAX_CONTENT_LENGTH=32*1024*1024)
if not app.secret_key: raise RuntimeError('DOCS_SECRET required')
def db():
 c=sqlite3.connect(STATE/'admin.db',timeout=30); c.row_factory=sqlite3.Row
 c.executescript('CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,password TEXT,role TEXT); CREATE TABLE IF NOT EXISTS drafts(path TEXT PRIMARY KEY,data BLOB,base TEXT,deleted INTEGER); CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY,at TEXT,actor TEXT,action TEXT,detail TEXT); CREATE TABLE IF NOT EXISTS pending(id INTEGER PRIMARY KEY CHECK(id=1),sha TEXT,paths TEXT);'); return c
@contextmanager
def lock():
 with open(STATE/'lock','a') as f:
  fcntl.flock(f,fcntl.LOCK_EX); yield

def run(*args,cwd=ROOT):
 p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=600,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GIT_SSH_COMMAND':'ssh -o BatchMode=yes'})
 if p.returncode: raise RuntimeError(p.stdout[-12000:])
 return p.stdout.strip()
def git(*args,cwd=ROOT): return run('git',*args,cwd=cwd)
def log(actor,action,detail):
 with db() as c: c.execute('INSERT INTO logs(at,actor,action,detail) VALUES(datetime("now"),?,?,?)',(actor,action,detail))
def pathcheck(p):
 if not re.fullmatch(r'source/[\w./ -]+',p) or any(x in ('','.','..') or x.startswith('.') for x in p.split('/')) or '/_templates/' in p: raise ValueError('非法路径')
 if Path(p).suffix.lower() not in {'.rst','.png','.jpg','.jpeg','.gif','.webp','.pdf','.txt','.cpp','.h','.hpp','.py','.json','.yaml','.yml','.zip','.csv'}: raise ValueError('不支持的文件类型')
 return p
def blob(sha,p):
 r=subprocess.run(['git','show',f'{sha}:{p}'],cwd=ROOT,capture_output=True); return r.stdout if r.returncode==0 else None
def digest(b): return hashlib.sha256(b).hexdigest() if b is not None else '-'
def remote():
 git('fetch','origin',BRANCH); return git('rev-parse','FETCH_HEAD')
def drafts():
 with db() as c: return [dict(r) for r in c.execute('SELECT * FROM drafts')]
def safe_rst(data):
 # Restrict executable/raw and file-reading directives in online edits.
 s=data.decode('utf-8');
 if re.search(r'(?im)^\s*\.\.\s+(?:raw|include|literalinclude|automodule|autoclass|autofunction|autodata|automethod|autodoc|csv-table)\s*::',s): raise ValueError('在线编辑禁止高风险指令')
 return s
@contextmanager
def workspace(sha):
 with tempfile.TemporaryDirectory(dir=STATE) as d:
  p=Path(d)/'repo'; git('worktree','add','--detach',str(p),sha)
  try: yield p
  finally: git('worktree','remove','--force',str(p))
def apply(p,sha,rows):
 for r in rows:
  name=pathcheck(r['path']); target=p/name
  if digest(blob(sha,name))!=r['base']: raise RuntimeError('远程冲突: '+name)
  if not target.resolve().is_relative_to(p.resolve()) or target.is_symlink(): raise ValueError('非法目标')
  if r['deleted']: target.unlink(missing_ok=True)
  else:
   if name.endswith('.rst'): safe_rst(r['data'])
   target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(r['data'])
def build(p,out):
 return run(sys.executable,'-m','sphinx','-E','-W','-b','html','-c','.', 'source',str(out),cwd=p)
def deploy(sha,p):
 releases=STATE/'releases'; releases.mkdir(exist_ok=True); dest=releases/sha
 if not dest.exists():
  with tempfile.TemporaryDirectory(dir=releases) as d:
   out=Path(d)/'html'; build(p,out); out.rename(dest)
 tmp=STATE/('link-'+secrets.token_hex(6)); tmp.symlink_to(dest); os.replace(tmp,STATE/'current')
def current():
 p=STATE/'current'; return p.resolve().name if p.is_symlink() else ''
def sync(actor='timer',publish=False,message=''):
 with lock():
  sha=remote()
  with db() as c: pending=c.execute('SELECT * FROM pending').fetchone()
  if pending:
   candidate=pending['sha']; paths=json.loads(pending['paths'])
   if sha!=candidate:
    # Retry only if remote is still the candidate parent; never overwrite remote work.
    if git('rev-parse',candidate+'^')==sha: git('push','origin',candidate+':refs/heads/'+BRANCH); sha=candidate
    elif subprocess.run(['git','merge-base','--is-ancestor',candidate,sha],cwd=ROOT).returncode!=0: raise RuntimeError('待发布提交与远程冲突，请管理员处理')
   with workspace(sha) as p: deploy(sha,p)
   with db() as c:
    c.executemany('DELETE FROM drafts WHERE path=?',[(x,) for x in paths]); c.execute('DELETE FROM pending')
   log(actor,'恢复发布',sha); return sha
  rows=drafts() if publish else []
  if publish and not rows: raise ValueError('没有待发布草稿')
  if not publish and current()==sha: return sha
  with workspace(sha) as p:
   if publish:
    apply(p,sha,rows)
    with tempfile.TemporaryDirectory(dir=STATE) as d: build(p,Path(d)/'html')
    git('add','-A','--','source',cwd=p)
    git('-c','user.name=CubeBraid Docs','-c','user.email=docs-bot@localhost','commit','-m','docs: '+message[:180],'-m','Editor: '+actor,cwd=p)
    sha=git('rev-parse','HEAD',cwd=p)
    git('update-ref','refs/cubebraid/pending',sha)
    with db() as c: c.execute('INSERT INTO pending VALUES(1,?,?)',(sha,json.dumps([r['path'] for r in rows])))
    git('push','origin',sha+':refs/heads/'+BRANCH,cwd=p)
   deploy(sha,p)
   if publish:
    with db() as c: c.execute('DELETE FROM drafts'); c.execute('DELETE FROM pending')
  log(actor,'发布' if publish else '远程同步',sha); return sha
@app.before_request
def guard():
 # Login is the only unauthenticated API operation. The admin HTML and its
 # static assets remain public so the sign-in screen can load; all data APIs
 # and every non-GET operation require an authenticated session.
 if request.path.startswith('/api/') and request.endpoint == 'login':
  return None
 needs_auth = request.path.startswith('/api/') or request.method in ('POST', 'PUT', 'PATCH', 'DELETE')
 if not needs_auth:
  return None
 if not session.get('user'):
  abort(401)
 with db() as c:
  user=c.execute('SELECT role FROM users WHERE name=?',(session['user'],)).fetchone()
 if not user:
  session.clear()
  abort(401)
 session['role']=user['role']
 if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
  if not hmac.compare_digest(request.headers.get('X-CSRF',''),session.get('csrf','!')):
   abort(403)
  if request.endpoint != 'logout' and session.get('role') not in ('admin','editor'):
   abort(403)

@app.errorhandler(Exception)
def error(e):
 from werkzeug.exceptions import HTTPException
 if isinstance(e,HTTPException): return jsonify(error=e.description),e.code
 return jsonify(error=str(e)),400
@app.post('/api/login')
def login():
 j=request.get_json(); name=j.get('name','')
 with db() as c: u=c.execute('SELECT * FROM users WHERE name=?',(name,)).fetchone()
 if not u or not check_password_hash(u['password'],j.get('password','')): time.sleep(1); abort(401)
 session.clear(); session.update(user=name,role=u['role'],csrf=secrets.token_hex(32)); log(name,'登录',''); return jsonify(csrf=session['csrf'],role=u['role'])
@app.get('/api/status')
def status():
 sha=current(); files=git('ls-tree','-r','--name-only',sha,'source').splitlines() if sha else []
 with db() as c: logs=[dict(r) for r in c.execute('SELECT * FROM logs ORDER BY id DESC LIMIT 100')]; pending=c.execute('SELECT sha FROM pending').fetchone()
 return jsonify(sha=sha,files=sorted(set(files)|{r['path'] for r in drafts()}),drafts=[r['path'] for r in drafts()],logs=logs,pending=pending['sha'] if pending else None,csrf=session['csrf'],role=session['role'])
@app.get('/api/file')
def file():
 p=pathcheck(request.args['path']); r=next((r for r in drafts() if r['path']==p),None); data=r['data'] if r else blob(current(),p)
 return jsonify(text=(data or b'').decode('utf-8',errors='replace'),deleted=bool(r and r['deleted']))
@app.post('/api/draft')
def draft():
 j=request.form if request.files else request.get_json(); p=pathcheck(j['path']); deleted=bool(j.get('deleted',False)); data=request.files['file'].read() if request.files else j.get('text','').encode()
 if not deleted and not request.files and Path(p).suffix.lower() not in {'.rst','.txt','.cpp','.h','.hpp','.py','.json','.yaml','.yml','.csv'}: raise ValueError('二进制资源请使用上传功能')
 if p.endswith('.rst') and not deleted: safe_rst(data)
 with lock(),db() as c:
  if c.execute('SELECT 1 FROM pending').fetchone(): raise ValueError('请先完成待发布任务')
  old=c.execute('SELECT base FROM drafts WHERE path=?',(p,)).fetchone(); base=old['base'] if old else digest(blob(current(),p))
  c.execute('INSERT OR REPLACE INTO drafts VALUES(?,?,?,?)',(p,data,base,int(deleted)))
 log(session['user'],'草稿',p); return jsonify(ok=True)
@app.post('/api/discard')
def discard():
 with lock(),db() as c:
  if c.execute('SELECT 1 FROM pending').fetchone(): raise ValueError('存在待发布任务')
  c.execute('DELETE FROM drafts WHERE path=?',(pathcheck(request.json['path']),))
 return jsonify(ok=True)
@app.post('/api/publish')
def publish():
 if session['role']!='admin': abort(403)
 return jsonify(sha=sync(session['user'],True,request.json.get('message','更新文档')))
@app.post('/api/sync')
def sync_api():
 if session['role']!='admin': abort(403)
 return jsonify(sha=sync(session['user']))
@app.post('/api/preview')
def preview():
 with lock(),workspace(current()) as p:
  apply(p,current(),drafts()); out=STATE/'previews'/session['csrf']; out.mkdir(parents=True,exist_ok=True); build(p,out)
 page=request.json.get('path','source/index.rst')
 page=pathcheck(page)
 return jsonify(url='/preview/'+session['csrf']+'/'+page.removeprefix('source/').removesuffix('.rst')+'.html')
@app.get('/preview/<token>/<path:p>')
def preview_file(token,p):
 if not session.get('user') or token!=session.get('csrf'): abort(403)
 r=send_from_directory(STATE/'previews'/token,p); r.headers['Content-Security-Policy']="sandbox allow-scripts; default-src 'self' data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'"; return r
@app.get('/api/history')
def history(): return jsonify(text=git('log','-30','--format=%h %ad %s','--date=short',current(),'--','source'))
@app.post('/api/logout')
def logout(): session.clear(); return jsonify(ok=True)
@app.get('/admin/assets/<path:p>')
def admin_assets(p):
 return send_from_directory(Path(__file__).parent/'assets',p)
@app.get('/admin/vendor/<path:p>')
def vendor(p): return send_from_directory(Path(__file__).parent/'vendor',p)
@app.get('/admin/')
def admin():
 r=send_from_directory(Path(__file__).parent,'index.html')
 r.headers['Cache-Control']='no-store, no-cache, must-revalidate, max-age=0'
 r.headers['Pragma']='no-cache'
 return r
@app.get('/')
@app.get('/<path:p>')
def public(p='index.html'):
 r=send_from_directory(STATE/'current',p); r.headers['Cache-Control']='no-cache'; return r
import sys as _sys
from advanced import register
register(_sys.modules[__name__])
if __name__=='__main__':
 if sys.argv[1]=='user':
  import getpass
  with db() as c: c.execute('INSERT OR REPLACE INTO users VALUES(?,?,?)',(sys.argv[2],generate_password_hash(getpass.getpass('Password: ')),sys.argv[3] if len(sys.argv)>3 else 'admin'))
 elif sys.argv[1]=='sync':
  try: print(sync())
  except Exception as e: log('timer','同步失败',str(e)); raise
