import re, urllib.request, urllib.parse, os, json, secrets, hashlib, hmac, time, getpass, sqlite3, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
def discussion_time(timestamp):
 return datetime.fromtimestamp(timestamp, EASTERN).strftime("%Y-%m-%d %I:%M %p %Z")

from http.cookies import SimpleCookie
ROOT=Path(__file__).resolve().parent
PUBLIC_ORIGIN=os.environ.get('SOSN_ORIGIN','http://127.0.0.1:8765').rstrip('/')
PRODUCTION=PUBLIC_ORIGIN.startswith('https://')
DB=Path(os.environ.get('SOSN_DB',str(ROOT/'private.sqlite3')))
DB.parent.mkdir(parents=True,exist_ok=True)
if os.environ.get('RAILWAY_ENVIRONMENT') and (not PRODUCTION or not os.environ.get('SOSN_DB')): raise RuntimeError('Set HTTPS SOSN_ORIGIN and persistent SOSN_DB')
lock=threading.RLock(); attempts={}
def db(): return sqlite3.connect(DB)
with db() as c:
 c.execute('create table if not exists account (username text primary key, salt text, digest text)');c.execute('create table if not exists state (key text primary key, value text)')
def digest(p,s): return hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
with db() as c: account=c.execute('select username,salt,digest from account').fetchone()
if not account:
 u=os.environ.get('SOSN_ADMIN_USER','').strip();p=os.environ.get('SOSN_ADMIN_PASSWORD','')
 if not u or not p: raise RuntimeError('Set SOSN_ADMIN_USER and SOSN_ADMIN_PASSWORD before first startup')
 if not u or len(u)>80 or not 16<=len(p)<=128: raise SystemExit('Invalid username or password confirmation.')
 salt=secrets.token_hex(16);account=(u,salt,digest(p,salt));del p
 with db() as c:c.execute('insert into account values (?,?,?)',account)
with db() as c:
 c.execute('create table if not exists fans (username text primary key, salt text, digest text)')
 c.execute('create table if not exists visits (day text, page text, count integer, primary key(day,page))')
 c.execute('create table if not exists fanstate (username text, key text, value text, primary key(username,key))')
with db() as c:
 c.execute('create table if not exists posts (id integer primary key autoincrement, game integer, parent integer, author text, body text, created integer)')
 c.execute('create index if not exists posts_game on posts(game,id)')
 c.execute('create table if not exists likes (post integer, username text, primary key(post,username))')
 c.execute('create table if not exists follows (username text, target text, primary key(username,target))')
with db() as c:
 if 'gif' not in [r[1] for r in c.execute('pragma table_info(posts)')]:c.execute("alter table posts add column gif text not null default ''")
with db() as c:
 c.execute('create table if not exists auth_sessions (token_hash text primary key, csrf text not null, role text not null, expires real not null)')
 c.execute('create index if not exists auth_sessions_expiry on auth_sessions(expires)')
with db() as c:
 c.execute("create table if not exists mini81 (username text primary key, wins integer not null, losses integer not null, last real not null)")
def mini_board():
 with db() as c:return [{"name":r[0],"wins":r[1],"losses":r[2]} for r in c.execute("select username,wins,losses from mini81 where wins+losses>=10 order by 1.0*wins/(wins+losses) desc,wins desc,username limit 3")]
def token_hash(t): return hashlib.sha256(t.encode()).hexdigest()
def session_row(t):
 if not t or len(t)>128:return None
 with db() as c:return c.execute('select csrf,role,expires from auth_sessions where token_hash=? and expires>?',(token_hash(t),time.time())).fetchone()
def role(t):
 row=session_row(t);return row[1] if row else None
def revoke(t):
 if t:
  with db() as c:c.execute('delete from auth_sessions where token_hash=?',(token_hash(t),))
def issue(t,u,remember):
 revoke(t);t=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(32)
 ttl=(7 if u=='admin' else 30)*86400 if remember else 28800
 with db() as c:c.execute('insert into auth_sessions values (?,?,?,?)',(token_hash(t),csrf,u,time.time()+ttl))
 cookie=f'sosn_session={t}; HttpOnly; SameSite=Strict; Path=/' + (f'; Max-Age={ttl}' if remember else '')
 return csrf,cookie
def verified_gif(gid):
 if not isinstance(gid,str) or not re.fullmatch(r'[A-Za-z0-9]{1,80}',gid):return ''
 key=os.environ.get('SOSN_GIPHY_KEY','')
 if not key:return ''
 try:
  url='https://api.giphy.com/v1/gifs/'+gid+'?'+urllib.parse.urlencode({'api_key':key,'rating':'g'})
  with urllib.request.urlopen(url,timeout=5) as r:d=json.load(r)['data']
  media=d['images']['fixed_width']['url'];u=urllib.parse.urlsplit(media)
  if d.get('rating')=='g' and u.scheme=='https' and re.fullmatch(r'media[0-9]*\.giphy\.com',u.netloc):return media
 except Exception:pass
 return ''

def public_profile(conn,u,photo=True):
 row=conn.execute("select value from fanstate where username=? and key='publicprofile'",(u,)).fetchone()
 p=json.loads(row[0]) if row else {}
 return {'name':u,'team':p.get('team',''),'avatar':p.get('avatar','') if photo else '', 'bio':p.get('bio',''),'banner':p.get('banner',''),'color':p.get('color','#f2ca78'),'bannerColor':p.get('bannerColor','#304159')}

def state():
 with db() as c:return {k:json.loads(v) for k,v in c.execute('select key,value from state')}
def valid(k,v):
 if k=='scoring63':
  counts=[11, 13, 14, 14, 10, 12, 9, 11, 14, 12]
  if not isinstance(v,list) or len(v)!=5:return False
  seen=set()
  for row in v:
   if not isinstance(row,dict) or set(row)!={'player','ppg'}:return False
   player=row['player'];ppg=row['ppg']
   if not isinstance(player,str) or not __import__('re').fullmatch(r'[0-9]:[0-9]{1,2}',player):return False
   i,j=map(int,player.split(':'))
   if j>=counts[i] or (i,j) in seen or type(ppg) not in (int,float) or not 0<=ppg<=150:return False
   seen.add((i,j))
  return True
 if k=='scores37':return isinstance(v,dict) and len(v)<=500 and all(isinstance(a,str) and len(a)<=250 and isinstance(b,list) and len(b)==2 and all(type(n)==int and 0<=n<=300 for n in b) and b[0]!=b[1] for a,b in v.items())
 if k=='playerRanks37':return isinstance(v,list) and len(v)==10 and all(isinstance(x,str) and __import__('re').fullmatch(r'[0-9]:[0-9]{1,2}',x) for x in v) and len(set(v))==10
 if k=='editorial32':return isinstance(v,dict) and set(v)=={'stats','playerNote','ranks','week','player','game','note'} and isinstance(v['ranks'],list) and all(type(x)==int for x in v['ranks']) and sorted(v['ranks'])==list(range(10)) and all(isinstance(v[x],str) and len(v[x])<=2000 for x in ('playerNote','week','player','game','note')) and isinstance(v['stats'],dict) and all(k in ('pts','reb','ast','stl','blk','fg','three','ft','gp') and type(n) in (int,float) and 0<=n<=1000 for k,n in v['stats'].items())
 return False
class Handler(BaseHTTPRequestHandler):
 def session(self):
  try:
   c=SimpleCookie(self.headers.get('Cookie',''));t=c['sosn_session'].value;v=session_row(t)
   if v:return t,v[0]
  except (KeyError,ValueError):pass
  return '', ''
 def reply(self,status,data,cookie=None,html=False):
  b=data if html else json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','text/html; charset=utf-8' if html else 'application/json');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Length',str(len(b)))
  if cookie:self.send_header('Set-Cookie',cookie)
  self.end_headers();self.wfile.write(b)
 def do_GET(self):
  from urllib.parse import urlsplit,parse_qs
  url=urlsplit(self.path); q=parse_qs(url.query); t,_=self.session(); u=role(t)
  if url.path=='/api/miniboard':return self.reply(200,{'rows':mini_board()})
  if url.path=='/api/gifconfig':return self.reply(200,{'key':os.environ.get('SOSN_GIPHY_KEY','')}) if u and u!='admin' else self.reply(403,{})
  if url.path in ('/api/posts','/api/users','/api/profile'):
   if not u:return self.reply(403,{})
   with db() as conn:
    if url.path=='/api/profile':
     target=q.get('u',[''])[0]
     if not conn.execute('select 1 from fans where username=?',(target,)).fetchone():return self.reply(404,{})
     return self.reply(200,{'profile':public_profile(conn,target),'following':bool(conn.execute('select 1 from follows where username=? and target=?',(u,target)).fetchone())})
    if url.path=='/api/users':
     term=q.get('q',[''])[0].lower()
     if not __import__('re').fullmatch('[a-z0-9_]{2,30}',term):return self.reply(400,{})
     rows=conn.execute('select username from fans where instr(username,?)=1 order by username limit 30',(term,)).fetchall()
     following={r[0] for r in conn.execute('select target from follows where username=?',(u,))}
     return self.reply(200,{'users':[{'username':r[0],'following':r[0] in following,**public_profile(conn,r[0])} for r in rows]})
    try:game=int(q.get('game',[''])[0]);assert -1<=game<10000
    except (ValueError,AssertionError):return self.reply(400,{})
    rows=conn.execute('select id,parent,author,body,created,gif from posts where game=? order by id desc limit 500',(game,)).fetchall()
    likes=conn.execute('select l.post,count(*),max(l.username=?) from likes l join posts p on p.id=l.post where p.game=? group by l.post',(u,game)).fetchall(); lm={r[0]:r[1:] for r in likes}
    return self.reply(200,{'posts':[{'key':r[0],'parent':r[1],'name':r[2],**public_profile(conn,r[2]),'text':r[3],'gif':r[5],'time':discussion_time(r[4]),'likes':lm.get(r[0],(0,0))[0],'liked':bool(lm.get(r[0],(0,0))[1]),'canDelete':u=='admin' or u==r[2]} for r in rows]})

  if self.path=='/health':return self.reply(200,{'ok':True})
  if self.path=='/privacy':return self.reply(200,(ROOT/'privacy.html').read_bytes(),html=True)
  if self.path=='/':return self.reply(200,(ROOT/'index.html').read_bytes(),html=True)
  if self.path=='/api/state':
   t,c=self.session();return self.reply(200,{'state':state(),'admin':role(t)=='admin','fan':role(t) if role(t) not in (None,'admin') else '', 'csrf':c})
  if self.path=='/api/analytics':
   t,c=self.session()
   if role(t)!='admin':return self.reply(403,{})
   with db() as conn: rows=conn.execute('select day,page,count from visits order by day desc,count desc limit 500').fetchall(); total=conn.execute('select coalesce(sum(count),0) from visits').fetchone()[0]; fans=conn.execute('select count(*) from fans').fetchone()[0]
   return self.reply(200,{'rows':rows,'total':total,'fans':fans})
  if self.path=='/api/fanstate':
   t,c=self.session();u=role(t)
   if not u or u=='admin':return self.reply(403,{})
   with db() as conn: data={k:json.loads(v) for k,v in conn.execute('select key,value from fanstate where username=?',(u,))}
   return self.reply(200,data)
  self.reply(404,{})
 def do_POST(self):
  if self.headers.get('Origin')!=PUBLIC_ORIGIN or self.headers.get('Content-Type')!='application/json':return self.reply(403,{})
  try:
   n=int(self.headers.get('Content-Length','0'));
   if not 0<n<=100000: return self.reply(413,{})
   v=json.loads(self.rfile.read(n));
   if not isinstance(v,dict): return self.reply(400,{})
  except Exception:return self.reply(400,{})
  with lock:
   now=time.time()
   with db() as conn:conn.execute("delete from auth_sessions where expires<=?",(now,))
   for key,values in list(attempts.items()):
    if not values or values[-1]<now-300: attempts.pop(key,None)
   t,c=self.session()
   if self.path=='/api/visit':
    page=v.get('page'); allowed=['Home','Conference Standings','Overall Standings','Admin’s Picks','Fan Picks','Scoring Leaders','Player Rankings','Teams','Game Center','My Teams','My Profile','Random Team','Weekly Spotlight','Fan Community','Season Simulator','Admin Studio','Settings','Fan Account','Analytics','Sponsors']
    if page not in allowed:return self.reply(400,{})
    with db() as conn:conn.execute('insert into visits values (date("now"),?,1) on conflict(day,page) do update set count=count+1',(page,))
    return self.reply(200,{})
   if self.path in ('/api/fanregister','/api/fanlogin'):
    ip='fan:'+self.client_address[0];now=time.time();a=[x for x in attempts.get(ip,[]) if now-x<300];attempts[ip]=a
    if len(a)>=8:return self.reply(429,{})
    a.append(now);u=v.get('username');p=v.get('password')
    if not isinstance(u,str) or not __import__('re').fullmatch('[a-zA-Z0-9_]{3,30}',u) or not isinstance(p,str) or not 12<=len(p)<=128:return self.reply(400,{})
    u=u.lower()
    if u in ('admin',account[0].lower()):return self.reply(400,{})
    with db() as conn:
     row=conn.execute('select salt,digest from fans where username=?',(u,)).fetchone()
     if self.path.endswith('register'):
      if PRODUCTION and os.environ.get('SOSN_ENABLE_REGISTRATION')!='yes':return self.reply(403,{'error':'Fan registration is closed. The operator must enable SOSN_ENABLE_REGISTRATION after privacy review.'})
      if v.get('ageConfirmed') is not True:return self.reply(400,{})
      if row:return self.reply(409,{})
      salt=secrets.token_hex(16);conn.execute('insert into fans values (?,?,?)',(u,salt,digest(p,salt)))
     elif not row or not hmac.compare_digest(digest(p,row[0]),row[1]):return self.reply(401,{})
    c,cookie=issue(t,u,v.get('remember') is True)
    return self.reply(200,{'fan':u,'csrf':c},cookie)
   if self.path=='/api/login':
    ip=self.client_address[0];now=time.time();a=[x for x in attempts.get(ip,[]) if now-x<300];attempts[ip]=a
    if len(a)>=5:return self.reply(429,{})
    a.append(now);p=v.get('password');u=v.get('username')
    if not isinstance(p,str) or len(p)>1024 or u!=account[0] or not hmac.compare_digest(digest(p,account[1]),account[2]):return self.reply(401,{})
    attempts.pop(ip,None);c,cookie=issue(t,'admin',v.get('remember') is True);return self.reply(200,{'admin':True,'csrf':c},cookie)
   if not t or not hmac.compare_digest(c,self.headers.get('X-CSRF-Token','')):return self.reply(403,{})
   if self.path=='/api/miniplay':
    u=role(t);pick=v.get('pick')
    if not u or u=='admin' or type(pick)!=int or pick not in (0,1):return self.reply(400,{})
    with db() as conn:
     old=conn.execute('select last from mini81 where username=?',(u,)).fetchone()
     if old and now-old[0]<2:return self.reply(429,{})
     a,b=50+secrets.randbelow(31),50+secrets.randbelow(31)
     while a==b:b=50+secrets.randbelow(31)
     win=int(pick==(0 if a>b else 1))
     conn.execute('insert into mini81 values (?,?,?,?) on conflict(username) do update set wins=wins+excluded.wins,losses=losses+excluded.losses,last=excluded.last',(u,win,1-win,now))
     record=conn.execute('select wins,losses from mini81 where username=?',(u,)).fetchone()
    return self.reply(200,{'score':[a,b],'record':record,'rows':mini_board()})
   if self.path=='/api/logout':revoke(t);return self.reply(200,{},'sosn_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
   if self.path in ('/api/post','/api/deletepost','/api/likepost','/api/follow'):
    u=role(t)
    if not u:return self.reply(403,{})
    with db() as conn:
     if self.path=='/api/follow':
      target=v.get('username')
      if u=='admin' or not isinstance(target,str) or target==u or not conn.execute('select 1 from fans where username=?',(target,)).fetchone():return self.reply(400,{})
      if conn.execute('select 1 from follows where username=? and target=?',(u,target)).fetchone():conn.execute('delete from follows where username=? and target=?',(u,target))
      else:conn.execute('insert into follows values (?,?)',(u,target))
      return self.reply(200,{})
     if self.path=='/api/post':
      game=v.get('game');parent=v.get('parent');body=v.get('text')
      if u=='admin' or type(game)!=int or not -1<=game<10000 or not isinstance(body,str) or not 0<=len(body.strip())<=500:return self.reply(400,{})
      if parent is not None and (type(parent)!=int or not conn.execute('select 1 from posts where id=? and game=? and parent is null',(parent,game)).fetchone()):return self.reply(400,{})
      if conn.execute('select 1 from posts where author=? and created>?',(u,int(now)-3)).fetchone():return self.reply(429,{})
      gid=v.get('gif','');gif=verified_gif(gid) if gid else ''
      if (gid and not gif) or (not body.strip() and not gif):return self.reply(400,{})
      conn.execute('insert into posts(game,parent,author,body,created,gif) values (?,?,?,?,?,?)',(game,parent,u,body.strip(),int(now),gif))
      return self.reply(200,{})
     key=v.get('id')
     if type(key)!=int:return self.reply(400,{})
     row=conn.execute('select author from posts where id=?',(key,)).fetchone()
     if not row:return self.reply(404,{})
     if self.path=='/api/deletepost':
      if u!='admin' and u!=row[0]:return self.reply(403,{})
      # Preserve other authors' replies when a parent is removed.
      conn.execute('update posts set parent=null where parent=?',(key,));conn.execute('delete from likes where post=?',(key,));conn.execute('delete from posts where id=?',(key,))
     else:
      if u=='admin':return self.reply(403,{})
      if conn.execute('select 1 from likes where post=? and username=?',(key,u)).fetchone():conn.execute('delete from likes where post=? and username=?',(key,u))
      else:conn.execute('insert into likes values (?,?)',(key,u))
     return self.reply(200,{})
   if self.path=='/api/profile':
    u=role(t); team=v.get('team'); avatar=v.get('avatar'); bio=v.get('bio')
    if not u or u=='admin':return self.reply(403,{})
    if team not in ['']+[str(i) for i in range(10)] or not isinstance(bio,str) or len(bio)>180 or not isinstance(avatar,str) or len(avatar)>45000:return self.reply(400,{})
    banner=v.get('banner',''); color=v.get('color','#f2ca78'); bannerColor=v.get('bannerColor','#304159')
    import re
    if not isinstance(banner,str) or len(banner)>45000 or any(not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in (color,bannerColor)):return self.reply(400,{})
    for avatar in (avatar,banner):
     if not avatar:continue
     import base64,re
     if not re.fullmatch(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',avatar):return self.reply(400,{})
     try:
      raw=base64.b64decode(avatar.split(',',1)[1],validate=True)
      if not (raw.startswith(b'\x89PNG\r\n\x1a\n') or raw.startswith(b'\xff\xd8\xff') or (raw.startswith(b'RIFF') and raw[8:12]==b'WEBP')):return self.reply(400,{})
     except ValueError:return self.reply(400,{})
    with db() as conn:conn.execute('insert or replace into fanstate values (?,?,?)',(u,'publicprofile',json.dumps({'team':team,'avatar':v.get('avatar'),'bio':bio,'banner':banner,'color':color,'bannerColor':bannerColor})))
    return self.reply(200,{})
   if self.path=='/api/fansave':
    u=role(t);k=v.get('key');x=v.get('value')
    if not u or u=='admin' or k!='favorites' or not isinstance(x,list) or len(x)>10 or any(type(i)!=int or not 0<=i<10 for i in x):return self.reply(400,{})
    with db() as conn:conn.execute('insert or replace into fanstate values (?,?,?)',(u,k,json.dumps(x)))
    return self.reply(200,{})
   if self.path=='/api/adminpick':
    if role(t)!='admin':return self.reply(403,{})
    key=v.get('key');winner=v.get('winner')
    if not isinstance(key,str) or len(key)>250 or not isinstance(winner,str):return self.reply(400,{})
    parts=key.split('|')
    from datetime import date,datetime
    from zoneinfo import ZoneInfo
    if len(parts)!=3 or winner not in parts[1:] or parts[1]>=parts[2]:return self.reply(400,{})
    try: game_date=date.fromisoformat(parts[0])
    except ValueError:return self.reply(400,{})
    if game_date<=datetime.now(ZoneInfo('America/New_York')).date():return self.reply(400,{})
    with db() as conn:
     conn.execute('BEGIN IMMEDIATE')
     row=conn.execute("select value from state where key='scores37'").fetchone()
     if row and key in json.loads(row[0]):return self.reply(400,{})
     row=conn.execute("select value from state where key='adminPicks74'").fetchone()
     picks=json.loads(row[0]) if row else {}
     if len(picks)>=500 and key not in picks:return self.reply(400,{})
     picks[key]=winner
     conn.execute('insert or replace into state values (?,?)',('adminPicks74',json.dumps(picks)))
    return self.reply(200,{'state':state()})
   if self.path=='/api/publish':
    if role(t)!='admin':return self.reply(403,{})
    k=v.get('key');x=v.get('value')
    if not valid(k,x):return self.reply(400,{})
    with db() as conn:conn.execute('insert or replace into state values (?,?)',(k,json.dumps(x)))
    return self.reply(200,{'state':state()})
   self.reply(404,{})
if __name__=='__main__':
 print('SOSN running at http://127.0.0.1:8765 — keep this terminal open.');ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
