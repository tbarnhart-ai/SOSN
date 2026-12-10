"""WSGI entry point. Single process, threaded production server."""
import json, io
from email.message import Message
from http import HTTPStatus
from server import Handler, PRODUCTION
class Request(Handler):
 def __init__(self,environ,start):
  self.path=environ.get('PATH_INFO','');self.start=start
  query=environ.get('QUERY_STRING','')
  if query:self.path+='?'+query
  self.headers=Message()
  for k,v in environ.items():
   if k.startswith('HTTP_'): self.headers[k[5:].replace('_','-')]=v
  self.headers['Content-Type']=environ.get('CONTENT_TYPE','');self.headers['Content-Length']=environ.get('CONTENT_LENGTH','0')
  # Normalize CSRF header spelling used by the original handler.
  self.rfile=environ['wsgi.input'];self.client_address=(environ.get('REMOTE_ADDR','unknown'),0)
  self.output=b''
 def reply(self,status,data,cookie=None,html=False):
  self.output=data if html else json.dumps(data,allow_nan=False).encode()
  headers=[('Content-Type','text/html; charset=utf-8' if html else 'application/json'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),('Permissions-Policy','camera=(), microphone=(), geolocation=()'),('Content-Length',str(len(self.output)))]
  if PRODUCTION: headers.append(('Strict-Transport-Security','max-age=31536000'))
  if cookie: headers.append(('Set-Cookie',cookie+('; Secure' if PRODUCTION else '')))
  self.start(f'{status} {HTTPStatus(status).phrase}',headers)
def application(environ,start_response):
 r=Request(environ,start_response)
 method=environ.get('REQUEST_METHOD')
 if method=='GET':r.do_GET()
 elif method=='POST':r.do_POST()
 else:r.reply(405,{})
 return [r.output]
