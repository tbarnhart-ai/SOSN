import base64, io
from PIL import Image, ImageOps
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
ALLOWED_ORIGINS={PUBLIC_ORIGIN}|({'https://sosnsports.com','https://www.sosnsports.com'} if PRODUCTION else set())
ALLOWED_ORIGINS.update(x.strip().rstrip('/') for x in os.environ.get('SOSN_EXTRA_ORIGINS','').split(',') if x.strip().startswith('https://'))
DB=Path(os.environ.get('SOSN_DB',str(ROOT/'private.sqlite3')))
DB.parent.mkdir(parents=True,exist_ok=True)
if os.environ.get('RAILWAY_ENVIRONMENT') and (not PRODUCTION or not os.environ.get('SOSN_DB')): raise RuntimeError('Set HTTPS SOSN_ORIGIN and persistent SOSN_DB')
lock=threading.RLock(); attempts={}
def db(): return sqlite3.connect(DB)
FIXTURES96=set(['2026-12-04|Eastern Brown|Lynchburg-Clay', '2026-12-08|Eastern Brown|Fairfield', '2026-12-12|Eastern Brown|Waverly', '2026-12-15|Eastern Brown|Whiteoak', '2026-12-18|Eastern Brown|West Union', '2026-12-19|Batavia|Eastern Brown', '2026-12-23|Eastern Brown|Hillsboro', '2026-12-29|Eastern Brown|Georgetown', '2026-12-30|Eastern Brown|TBD', '2027-01-05|Eastern Brown|Peebles', '2027-01-08|Eastern Brown|Ripley', '2027-01-09|Eastern Beaver|Eastern Brown', '2027-01-12|Eastern Brown|Manchester', '2027-01-15|Eastern Brown|North Adams', '2027-01-16|Eastern Brown|Williamsburg', '2027-01-19|Eastern Brown|Lynchburg-Clay', '2027-01-22|Eastern Brown|Fayetteville-Perry', '2027-01-29|Eastern Brown|West Union', '2027-01-30|Eastern Brown|South Webster', '2027-02-05|Eastern Brown|Ripley', '2027-02-09|Eastern Brown|Miami Trace', '2027-02-13|Eastern Brown|North Adams', '2026-12-04|North Adams|West Union', '2026-12-08|North Adams|Peebles', '2026-12-11|North Adams|Waverly', '2026-12-12|Augusta|North Adams', '2026-12-15|Manchester|North Adams', '2026-12-18|North Adams|Ripley', '2026-12-19|Lynchburg-Clay|North Adams', '2026-12-28|North Adams|Southeastern', '2027-01-02|North Adams|Paint Valley', '2027-01-05|Fayetteville-Perry|North Adams', '2027-01-12|North Adams|Whiteoak', '2027-01-16|Blanchester|North Adams', '2027-01-19|North Adams|West Union', '2027-01-22|Lynchburg-Clay|North Adams', '2027-01-26|Hillsboro|North Adams', '2027-01-29|North Adams|Ripley', '2027-01-30|NHCA|North Adams', '2027-02-05|Fairfield|North Adams', '2027-02-06|North Adams|Wheelersburg', '2027-02-12|North Adams|Western Brown', '2026-12-01|Blanchester|Lynchburg-Clay', '2026-12-05|Augusta|Lynchburg-Clay', '2026-12-08|Fayetteville-Perry|Lynchburg-Clay', '2026-12-15|Lynchburg-Clay|Peebles', '2026-12-22|Lynchburg-Clay|McClain', '2026-12-29|Lynchburg-Clay|Paint Valley', '2027-01-05|Lynchburg-Clay|Whiteoak', '2027-01-08|Lynchburg-Clay|West Union', '2027-01-09|Amanda-Clearcreek|Lynchburg-Clay', '2027-01-12|Fairfield|Lynchburg-Clay', '2027-01-15|Lynchburg-Clay|Ripley', '2027-01-29|Lynchburg-Clay|Manchester', '2027-02-02|Hillsboro|Lynchburg-Clay', '2027-02-05|Lynchburg-Clay|West Union', '2027-02-09|Felicity-Franklin|Lynchburg-Clay', '2027-02-12|Lynchburg-Clay|Ripley', '2027-02-16|East Clinton|Lynchburg-Clay', '2027-02-19|Lynchburg-Clay|Western Brown', '2026-12-04|Ripley|Whiteoak', '2026-12-11|Ripley|West Union', '2026-12-15|Fairfield|Ripley', '2026-12-28|Glenwood|Ripley', '2026-12-29|Glenwood|Ripley', '2027-01-02|Green|Ripley', '2027-01-05|Manchester|Ripley', '2027-01-16|Ripley|Sciotoville Community', '2027-01-22|Ripley|West Union', '2027-01-26|Fayetteville-Perry|Ripley', '2027-02-02|Felicity-Franklin|Ripley', '2027-02-06|Clay|Ripley', '2026-12-01|Green|West Union', '2026-12-08|Manchester|West Union', '2026-12-12|Felicity-Franklin|West Union', '2026-12-15|Fayetteville-Perry|West Union', '2026-12-22|Bethel-Tate|West Union', '2027-01-05|Fairfield|West Union', '2027-01-09|Glenwood|West Union', '2027-01-15|East Clinton|West Union', '2027-01-16|Clay|West Union', '2027-01-26|West Union|Whiteoak', '2027-02-02|Blanchester|West Union', '2027-02-06|Scioto Christian|West Union', '2027-02-16|Glenwood|West Union', '2027-02-19|Felicity-Franklin|West Union', '2026-12-01|Fairfield|Valley', '2026-12-04|Fairfield|Fayetteville-Perry', '2026-12-11|Fairfield|Manchester', '2026-12-12|Cedarville|Fairfield', '2026-12-18|Fairfield|Peebles', '2026-12-19|Fairfield|John Marshall', '2026-12-29|East Clinton|Fairfield', '2027-01-02|Fairfield|Southern', '2027-01-09|Fairfield|Georgetown', '2027-01-15|Fairfield|Whiteoak', '2027-01-19|Fairfield|Fayetteville-Perry', '2027-01-22|Fairfield|Manchester', '2027-01-26|Fairfield|Miami Trace', '2027-01-29|Fairfield|Peebles', '2027-02-09|Fairfield|Hillsboro', '2027-02-12|Fairfield|Whiteoak', '2027-02-16|Fairfield|McClain', '2027-02-19|Fairfield|Paint Valley', '2026-12-04|Manchester|Peebles', '2026-12-05|Felicity-Franklin|Peebles', '2026-12-11|Peebles|Whiteoak', '2026-12-29|Peebles|Williamsburg', '2027-01-08|Fayetteville-Perry|Peebles', '2027-01-09|Peebles|Western Latham', '2027-01-12|Peebles|Ripley', '2027-01-16|New Bremen|Peebles', '2027-01-19|Manchester|Peebles', '2027-01-22|Peebles|Whiteoak', '2027-01-23|Circleville|Peebles', '2027-01-30|Peebles|Racine Southern', '2027-02-02|Logan Elm|Peebles', '2027-02-05|Fayetteville-Perry|Peebles', '2027-02-12|Peebles|West Union', '2027-02-13|Ironton|Peebles', '2027-02-16|Northwest|Peebles', '2026-12-01|Notre Dame|Whiteoak', '2026-12-08|South Webster|Whiteoak', '2026-12-18|Fayetteville-Perry|Whiteoak', '2026-12-22|Whiteoak|Williamsburg', '2026-12-29|McClain|Whiteoak', '2026-12-30|Northwest|Whiteoak', '2027-01-08|Manchester|Whiteoak', '2027-01-09|Paint Valley|Whiteoak', '2027-01-16|Piketon|Whiteoak', '2027-01-29|Fayetteville-Perry|Whiteoak', '2027-01-30|Western Brown|Whiteoak', '2027-02-05|Manchester|Whiteoak', '2027-02-19|East Clinton|Whiteoak', '2026-12-11|Fayetteville-Perry|New Miami', '2026-12-12|Fayetteville-Perry|Williamsburg', '2026-12-29|Fayetteville-Perry|Western Brown', '2027-01-15|Fayetteville-Perry|Manchester', '2027-02-02|Fayetteville-Perry|RCCA', '2027-02-12|Fayetteville-Perry|Manchester', '2027-02-16|Clermont Northeastern|Fayetteville-Perry', '2026-12-18|Glenwood|Manchester', '2026-12-19|Clay|Manchester', '2026-12-22|Manchester|Notre Dame', '2026-12-29|Green|Manchester', '2027-01-02|Blanchester|Manchester', '2027-01-16|Georgetown|Manchester', '2027-01-30|Manchester|Portsmouth', '2027-02-09|Manchester|Southeastern', '2027-02-16|Felicity-Franklin|Manchester'])
with db() as c:
 c.execute('create table if not exists contact112 (id integer primary key, created integer, topic text, message text)')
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
PLAYER_IDS98=set(['0:0', '0:1', '0:2', '0:3', '0:4', '0:5', '0:6', '0:7', '0:8', '0:9', '0:10', '1:0', '1:1', '1:2', '1:3', '1:4', '1:5', '1:6', '1:7', '1:8', '1:9', '1:10', '1:11', '1:12', '2:0', '2:1', '2:2', '2:3', '2:4', '2:5', '2:6', '2:7', '2:8', '2:9', '2:10', '2:11', '2:12', '2:13', '3:0', '3:1', '3:2', '3:3', '3:4', '3:5', '3:6', '3:7', '3:8', '3:9', '3:10', '3:11', '3:12', '3:13', '4:0', '4:1', '4:2', '4:3', '4:4', '4:5', '4:6', '4:7', '4:8', '4:9', '5:0', '5:1', '5:2', '5:3', '5:4', '5:5', '5:6', '5:7', '5:8', '5:9', '5:10', '5:11', '6:0', '6:1', '6:2', '6:3', '6:4', '6:5', '6:6', '6:7', '6:8', '7:0', '7:1', '7:2', '7:3', '7:4', '7:5', '7:6', '7:7', '7:8', '7:9', '7:10', '8:0', '8:1', '8:2', '8:3', '8:4', '8:5', '8:6', '8:7', '8:8', '8:9', '8:10', '8:11', '8:12', '8:13', '9:0', '9:1', '9:2', '9:3', '9:4', '9:5', '9:6', '9:7', '9:8', '9:9', '9:10', '9:11'])
with db() as c:
 c.execute("create table if not exists claims98 (player text primary key, username text unique not null, status text not null)")
 c.execute("create table if not exists player98 (player text primary key, value text not null)")
 c.execute("create table if not exists review98 (player text primary key, value text not null)")
def approved98(c,u):
 return bool(c.execute("select 1 from claims98 where username=? and status='approved'",(u,)).fetchone())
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
 cookie=f'sosn_session={t}; HttpOnly; SameSite=Lax; Path=/' + (f'; Max-Age={ttl}' if remember else '')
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

def clean_photo(value,limit):
 if not value:return ''
 try:
  raw=base64.b64decode(value.split(',',1)[1],validate=True)
  with Image.open(io.BytesIO(raw)) as im:
   if im.width*im.height>16000000:return None
   im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((1600,1600))
   for quality in (90,80,65,45):
    out=io.BytesIO();im.save(out,format='JPEG',quality=quality)
    result='data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()
    if len(result)<=limit:return result
 except Exception:pass
 return None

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
  if url.path=='/api/rosterheights111':
   with db() as conn:
    heights={}
    for player,raw in conn.execute("select p.player,p.value from player98 p join claims98 c on p.player=c.player where c.status='approved'"):
     height=json.loads(raw).get('height','')
     if height:heights[player]=height
   return self.reply(200,{'heights':heights})
  if url.path=='/api/player98':
   player=q.get('id',[''])[0]
   if player not in PLAYER_IDS98:return self.reply(400,{})
   with db() as conn:
    row=conn.execute('select value from player98 where player=?',(player,)).fetchone()
    claim=conn.execute('select username,status from claims98 where player=?',(player,)).fetchone()
    return self.reply(200,{'profile':json.loads(row[0]) if row else {},'claimed':bool(claim),'mine':claim[1] if claim and claim[0]==u else '', 'verified':bool(claim and claim[1]=='approved')})
  if url.path=='/api/claims98':
   if u!='admin':return self.reply(403,{})
   with db() as conn:return self.reply(200,{'claims':list(conn.execute('select player,username,status from claims98')),'reviews':[(p,json.loads(v)) for p,v in conn.execute('select player,value from review98')]})
  if url.path=='/api/fanvotes96':
   votes={}
   with db() as conn:
    for (raw,) in conn.execute("select value from fanstate join fans using(username) where key='seasonPicks'"):
     for key,winner in json.loads(raw).items():
      if key in FIXTURES96 and winner in key.split('|')[1:]:
       v=votes.setdefault(key,{});v[winner]=v.get(winner,0)+1
   return self.reply(200,{'votes':votes})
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

  if url.path=='/contact':return self.reply(200,(ROOT/'contact.html').read_bytes(),html=True)
  if url.path=='/api/contact112':
   if u!='admin':return self.reply(403,{})
   with db() as conn:return self.reply(200,{'messages':conn.execute('select id,created,topic,message from contact112 order by id desc limit 200').fetchall()})
  if self.path=='/health':return self.reply(200,{'ok':True})
  if url.path=='/privacy':return self.reply(200,(ROOT/'privacy.html').read_bytes(),html=True)
  if url.path=='/':
   ga=os.environ.get('SOSN_GA_ID','').strip()
   if not re.fullmatch(r'G-[A-Z0-9]{4,20}',ga):ga=''
   return self.reply(200,(ROOT/'index.html').read_bytes().replace(b'__SOSN_GA114__',ga.encode()),html=True)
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
  if self.headers.get('Origin') not in ALLOWED_ORIGINS or self.headers.get('Content-Type','').split(';')[0].strip()!='application/json':return self.reply(403,{'error':'Website address not authorized. Open the official HTTPS SOSN address.'})
  try:
   n=int(self.headers.get('Content-Length','0'));
   if not 0<n<=(5300000 if self.path=='/api/edit98' else 100000): return self.reply(413,{})
   v=json.loads(self.rfile.read(n));
   if not isinstance(v,dict): return self.reply(400,{})
  except Exception:return self.reply(400,{})
  with lock:
   now=time.time()
   with db() as conn:conn.execute("delete from auth_sessions where expires<=?",(now,))
   for key,values in list(attempts.items()):
    if not values or values[-1]<now-300: attempts.pop(key,None)
   t,c=self.session()
   if self.path=='/api/contact112':
    topic=v.get('topic');message=v.get('message');trap=v.get('website','')
    if trap or topic not in ('General','Score correction','Privacy','News tip','Sponsorship') or not isinstance(message,str) or not 10<=len(message.strip())<=1500:return self.reply(400,{'error':'Enter a valid message (10–1500 characters).'})
    key='contact:'+self.client_address[0];a=[x for x in attempts.get(key,[]) if now-x<300]
    if len(a)>=3:return self.reply(429,{'error':'Please try again in five minutes.'})
    a.append(now);attempts[key]=a
    with db() as conn:
     conn.execute('delete from contact112 where created<?',(int(now)-90*86400,))
     conn.execute('insert into contact112(created,topic,message) values (?,?,?)',(int(now),topic,message.strip()))
    return self.reply(200,{'ok':True})
   if self.path=='/api/visit':
    page=v.get('page'); allowed=['Home','Standings','Player Hub','Conference Standings','Overall Standings','Admin’s Picks','Fan Picks','Scoring Leaders','Player Rankings','Teams','Game Center','My Teams','My Profile','Random Team','Weekly Spotlight','Fan Community','Season Simulator','Admin Studio','Settings','Fan Account','Analytics','Sponsors']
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
   u=role(t)
   if self.path in ('/api/profile',) and u!='admin':
    with db() as conn:
     if not approved98(conn,u):return self.reply(403,{'error':'Verified player account required'})
   if self.path in ('/api/claim98','/api/edit98','/api/review98'):
    player=v.get('player')
    if not isinstance(player,str) or player not in PLAYER_IDS98:return self.reply(400,{})
    with db() as conn:
     if self.path=='/api/claim98':
      if not u or u=='admin':return self.reply(403,{})
      try:conn.execute("insert into claims98 values (?,?,'pending')",(player,u))
      except sqlite3.IntegrityError:return self.reply(409,{})
     elif self.path=='/api/edit98':
      if not conn.execute("select 1 from claims98 where player=? and username=? and status='approved'",(player,u)).fetchone():return self.reply(403,{})
      data={k:v.get(k,'') for k in ('bio','stats','photo','avatar','instagram','tiktok')}
      height=v.get('height','')
      if not isinstance(height,str) or (height and (not re.fullmatch(r'[0-9]{2}',height) or not 36<=int(height)<=95)):return self.reply(400,{'error':'Select a valid roster height.'})
      data['height']=str(int(height)//12)+"'"+str(int(height)%12)+'"' if height else '' 
      if any(not isinstance(x,str) for x in data.values()) or len(data['bio'])>500 or len(data['stats'])>500 or len(data['photo'])>4000000:return self.reply(400,{})
      if data['photo'] and not re.fullmatch(r'data:image/jpeg;base64,[A-Za-z0-9+/=]+',data['photo']):return self.reply(400,{})
      if len(data['avatar'])>1000000 or (data['avatar'] and not re.fullmatch(r'data:image/jpeg;base64,[A-Za-z0-9+/=]+',data['avatar'])):return self.reply(400,{})
      for field,limit in (('photo',4000000),('avatar',1000000)):
       data[field]=clean_photo(data[field],limit)
       if data[field] is None:return self.reply(400,{'error':'Invalid or oversized photo.'})
      for platform,limit in (('instagram',30),('tiktok',24)):
       raw=data[platform].strip()
       if raw and ('/' in raw or ':' in raw):
        try:
         url=urllib.parse.urlsplit(raw if '://' in raw else 'https://'+raw)
         if url.scheme not in ('http','https') or url.netloc.lower() not in (platform+'.com','www.'+platform+'.com'):raise ValueError()
         parts=url.path.strip('/').split('/')
         if len(parts)!=1 or (platform=='tiktok' and not parts[0].startswith('@')):raise ValueError()
         raw=parts[0]
        except ValueError:return self.reply(400,{'error':'Enter a '+platform+' profile URL or username, not a post or video link.'})
       raw=raw.removeprefix('@')
       if raw and not re.fullmatch(r'[A-Za-z0-9_.]{1,'+str(limit)+'}',raw):return self.reply(400,{'error':'Invalid '+platform+' username.'})
       data[platform]=raw
      if (data['instagram'] or data['tiktok']) and v.get('consent') is not True:return self.reply(400,{'error':'Confirm permission and guardian consent where required before submitting social links.'})
      conn.execute('insert or replace into review98 values (?,?)',(player,json.dumps(data)))
     else:
      if u!='admin':return self.reply(403,{})
      action=v.get('action')
      if action=='approve':conn.execute("update claims98 set status='approved' where player=?",(player,))
      elif action in ('deny','revoke'):
       for table in ('claims98','player98','review98'):conn.execute('delete from '+table+' where player=?',(player,))
      elif action=='publish':
       row=conn.execute('select value from review98 where player=?',(player,)).fetchone()
       if row and conn.execute("select 1 from claims98 where player=? and status='approved'",(player,)).fetchone():conn.execute('insert or replace into player98 values (?,?)',(player,row[0]))
       conn.execute('delete from review98 where player=?',(player,))
      elif action=='reject':conn.execute('delete from review98 where player=?',(player,))
      else:return self.reply(400,{})
    return self.reply(200,{})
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
   if self.path=='/api/logout':revoke(t);return self.reply(200,{},'sosn_session=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0')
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
    # re imported at module scope
    if not isinstance(banner,str) or len(banner)>45000 or any(not isinstance(c,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',c) for c in (color,bannerColor)):return self.reply(400,{})
    for avatar in (avatar,banner):
     if not avatar:continue
     import base64
     if not re.fullmatch(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',avatar):return self.reply(400,{})
     try:
      raw=base64.b64decode(avatar.split(',',1)[1],validate=True)
      if not (raw.startswith(b'\x89PNG\r\n\x1a\n') or raw.startswith(b'\xff\xd8\xff') or (raw.startswith(b'RIFF') and raw[8:12]==b'WEBP')):return self.reply(400,{})
     except ValueError:return self.reply(400,{})
    for field in ('avatar','banner'):
     v[field]=clean_photo(v.get(field,''),45000)
     if v[field] is None:return self.reply(400,{'error':'Invalid or oversized image.'})
    banner=v['banner']
    with db() as conn:conn.execute('insert or replace into fanstate values (?,?,?)',(u,'publicprofile',json.dumps({'team':team,'avatar':v.get('avatar'),'bio':bio,'banner':banner,'color':color,'bannerColor':bannerColor})))
    return self.reply(200,{})
   if self.path=='/api/fansave':
    u=role(t);k=v.get('key');x=v.get('value')
    if not u or u=='admin' or k!='favorites' or not isinstance(x,list) or len(x)>10 or any(type(i)!=int or not 0<=i<10 for i in x):return self.reply(400,{})
    with db() as conn:conn.execute('insert or replace into fanstate values (?,?,?)',(u,k,json.dumps(x)))
    return self.reply(200,{})
   if self.path=='/api/fanpick96':
    u=role(t);key=v.get('key');winner=v.get('winner')
    if not u or u=='admin':return self.reply(403,{})
    if not isinstance(key,str) or key not in FIXTURES96 or winner not in key.split('|')[1:]:return self.reply(400,{})
    if key.split('|')[0]<=__import__("datetime").datetime.now(EASTERN).date().isoformat():return self.reply(400,{})
    with db() as conn:
     conn.execute('BEGIN IMMEDIATE')
     row=conn.execute("select value from state where key='scores37'").fetchone()
     if row and key in json.loads(row[0]):return self.reply(400,{})
     row=conn.execute("select value from fanstate where username=? and key='seasonPicks'",(u,)).fetchone()
     picks=json.loads(row[0]) if row else {};picks[key]=winner
     conn.execute('insert or replace into fanstate values (?,?,?)',(u,'seasonPicks',json.dumps(picks)))
    return self.reply(200,{'picks':picks})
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
