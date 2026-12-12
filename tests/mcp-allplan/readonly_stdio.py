"""Temporary QA, one read-only operation. Standard input/output only."""
import sys,json,time,secrets
from pathlib import Path
w=Path(__file__).resolve().parent
ver=sys.argv[1]
assert ver in ('2024','2027')
def write(message):
 print(json.dumps(message),flush=True)
def handle():
 req=w/(ver+'-request.json')
 ans=w/(ver+'-response.json')
 nonce=secrets.token_hex(16)
 msg=dict(version=ver,tool='read_test_inventory',nonce=nonce,expiry=time.time()+93)
 stage=req.with_suffix('.tmp')
 stage.write_text(json.dumps(msg),encoding='utf8')
 stage.replace(req)
 try:
  while time.time()<msg['expiry']:
   if ans.is_file():
    res=json.loads(ans.read_text('utf8'))
    if res.get('nonce')==nonce:
     return dict(content=[dict(type='text',text=json.dumps(res['result']))],isError='error' in res['result'])
   time.sleep(.15)
  return dict(content=[dict(type='text',text='timeout')],isError=True)
 finally:
  if req.exists() and json.loads(req.read_text('utf8'))==msg:req.unlink()
for line in sys.stdin:
 msg=json.loads(line)
 method=msg.get('method')
 if 'id' not in msg:continue
 r=dict(jsonrpc="2.0",id=msg["id"])
 params=msg.get('params',{})
 if method=='initialize':
  proto=params.get('protocolVersion')
  r['result']=dict(protocolVersion=proto if proto in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25'] else '2025-06-18',capabilities={'tools':{}},serverInfo={'name':'bim-copy-audit','version':'1.0'})
 elif method=='tools/list':
  r['result']={'tools':[dict(name='read_test_inventory',description='Read counts in the single expected Allplan QA copy. Requires local PythonPart invocation.',inputSchema={'type':'object','properties':{},'additionalProperties':False},annotations={'readOnlyHint':True,'openWorldHint':False})]}
 elif method=='ping':r['result']={}
 elif method=='tools/call' and params.get('name')=='read_test_inventory' and not params.get('arguments'):r['result']=handle()
 else:r['error']=dict(code=-32601,message="Unsupported method")
 write(r)
