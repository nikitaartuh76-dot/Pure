"""Regression & security self-check for Prism."""
import json,re,subprocess,tempfile,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import core,harness,icon_resolver

def check_icons_integrity():
    html=(ROOT/'index.html').read_text(encoding='utf-8')
    avail={p.stem for p in (ROOT/'icons').glob('*.svg')}
    referenced=set(re.findall(r"ic\('([a-z0-9-]+)'",html))
    referenced.update(re.findall(r":'([a-z0-9-]+)'",html[html.find('KIND_ICON'):html.find('const ic=')]))
    referenced.update(re.findall(r":'([a-z0-9-]+)'",html[html.find('setupChromeIcons'):html.find('for(const [id')]))
    missing=referenced-avail
    assert not missing,f'Missing SVG icon files: {sorted(missing)}'

def check_dynamic_local_icon_and_security():
    with tempfile.TemporaryDirectory() as td:
        base=Path(td)
        secret=base/'secret.png'
        secret.write_bytes(b'\x89PNG\r\n\x1a\n'+b'0'*120)
        d=base/'custom-plugin'
        (d/'images').mkdir(parents=True)
        (d/'images'/'custom-logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>',encoding='utf-8')
        assert icon_resolver.find_local_icon(d).startswith('data:image/svg+xml;base64,')
        # Path traversal and absolute path overrides must be rejected
        d2=base/'evil-plugin';d2.mkdir()
        assert icon_resolver.find_local_icon(d2,{'logo':str(secret)})==''
        assert icon_resolver.find_local_icon(d2,{'logo':'sub/../../secret.png'})==''
        # Unsafe SVG rejected
        d3=base/'xss-plugin';d3.mkdir()
        (d3/'logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',encoding='utf-8')
        assert icon_resolver.find_local_icon(d3)==''
    # SSRF/IPv6/intranet guards
    assert icon_resolver.public_domain('http://[::1]:8080/mcp')==''
    assert icon_resolver.public_domain('http://[fe80::1]/')==''
    assert icon_resolver.public_domain('http://jenkins:8080')==''
    assert icon_resolver.public_domain('https://mcp.notion.com/mcp')=='mcp.notion.com'

def check_secret_redaction():
    s=harness.clean('{"api_key": "live_secret_999", "GITHUB_TOKEN": "abc123456"} postgres://adm:pass123@db/app max_tokens=4096')
    assert 'live_secret_999' not in s and 'abc123456' not in s and 'pass123' not in s,s
    assert 'max_tokens=4096' in s,s

def check_readonly_no_escalation():
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'config.json';p.write_text('{}',encoding='utf-8')
        k1=harness.reg(p,False);k2=harness.reg(p,True)
        assert k1==k2 and harness.FILES[k1][1] is False

def check_js_syntax():
    html=(ROOT/'index.html').read_text(encoding='utf-8')
    m=re.search(r'<script>([\s\S]*)</script>',html)
    assert m,'<script> block missing in index.html'
    with tempfile.NamedTemporaryFile('w',suffix='.js',encoding='utf-8',delete=False) as f:
        f.write(m.group(1));js_path=Path(f.name)
    try:
        r=subprocess.run(['node','--check',str(js_path)],capture_output=True,text=True)
        assert r.returncode==0,f'JS syntax error: {r.stderr}'
    finally:
        js_path.unlink(missing_ok=True)

def check_rpc():
    proc=subprocess.Popen([sys.executable,'-I','-u','-X','utf8','core.py'],cwd=ROOT,
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8')
    def rpc_raw(line):
        proc.stdin.write(line+'\n');proc.stdin.flush()
        return json.loads(proc.stdout.readline())
    def rpc(seq,op,**kw):
        msg=rpc_raw(json.dumps({'seq':seq,'op':op,**kw}))
        assert msg['seq']==seq and 'error' not in msg,msg
        return msg['result']
    try:
        # Adversarial non-dict JSON must NOT crash the daemon
        for bad in ('123','null','[1,2]','"str"','{broken'):
            resp=rpc_raw(bad)
            assert 'error' in resp,resp
        lst=rpc(1,'list')
        assert isinstance(lst['sessions'],list) and len(lst['icons'])>=40
        for i,app in enumerate(('Codex','Antigravity','Claude Code'),2):
            rep=rpc(i,'inspect',app=app)
            assert rep['app']==app and set(rep['inv'])=={'rules','skills','plugins','mcp','hooks'}
            assert 'messages' in rep and 'instructions' in rep and 'advice' not in rep
            if rep['inv']['rules']:
                k=rep['inv']['rules'][0]['key']
                fd=rpc(10+i,'read',key=k)
                assert fd['text'] and fd['version']
        polled=rpc(30,'poll',app='Antigravity',overview=True)
        assert 'snapshot' in polled and polled['snapshot']['app']=='Antigravity' and polled['snapshot'].get('hash')
        polled2=rpc(31,'poll',app='Antigravity',overview=True,hash=polled['snapshot']['hash'])
        assert polled2.get('unchanged') is True and 'snapshot' not in polled2
    finally:
        proc.stdin.close();proc.wait(timeout=5)

def check_parser_adversarial():
    # 1. Antigravity update_steps sentinel alignment + empty CommandLine + non-dict lines
    with tempfile.NamedTemporaryFile('w',suffix='.jsonl',encoding='utf-8',delete=False) as f:
        rows=[
            None, 123, [],
            {'type':'USER_INPUT','created_at':'2026-01-01T10:00:00Z','content':'<USER_REQUEST>\nТест\n</USER_REQUEST>'},
            {'type':'PLANNER_RESPONSE','created_at':'2026-01-01T10:00:01Z','model':'gemini-pro','input_tokens':10000,'cache_read_tokens':2000,'tool_calls':[
                {'name':'update_steps','args':{'steps':'[]'}},
                {'name':'run_command','args':{'CommandLine':'""'}}
            ]},
            {'type':'GENERIC','created_at':'2026-01-01T10:00:02Z','exit_code':0,'content':'OK'},
            {'type':'GENERIC','created_at':'2026-01-01T10:00:03Z','exit_code':1,'content':'real error output'},
            {'type':'PLANNER_RESPONSE','created_at':'2026-01-01T10:00:04Z','model':'gemini-pro','input_tokens':500,'cache_read_tokens':12100,'tool_calls':[]}
        ]
        for r in rows:f.write(json.dumps(r)+'\n')
        p=Path(f.name)
    try:
        s=harness.agy_session(str(p))
        assert len(s['messages'])==1 and len(s['messages'][0]['calls'])==1
        c=s['messages'][0]['calls'][0]
        assert c['ok'] is False and 'real error output' in c['detail'] and c['tokens']==600,c
    finally:
        p.unlink(missing_ok=True)
    # 2. Claude Code empty Bash + tool_result + isMeta + base64 image stripping
    with tempfile.NamedTemporaryFile('w',suffix='.jsonl',encoding='utf-8',delete=False) as f:
        rows=[
            {'type':'user','isMeta':True,'message':{'content':'<system-reminder>hi</system-reminder>'}},
            {'type':'user','message':{'content':'Привет'}},
            {'type':'assistant','message':{'model':'claude-opus','usage':{'input_tokens':5000},'content':[{'type':'tool_use','id':'t1','name':'Bash','input':{'command':''}}]}},
            {'type':'user','message':{'content':[{'type':'tool_result','tool_use_id':'t1','content':[{'type':'image','source':{'data':'A'*50000}}]}]}}
        ]
        for r in rows:f.write(json.dumps(r)+'\n')
        p=Path(f.name)
    try:
        s=harness.claude_session(str(p))
        assert len(s['messages'])==1 and len(s['messages'][0]['calls'])==1
        assert s['messages'][0]['calls'][0]['tokens']<200
    finally:
        p.unlink(missing_ok=True)
    # 3. Codex McpToolCall dedup
    with tempfile.NamedTemporaryFile('w',suffix='.jsonl',encoding='utf-8',delete=False) as f:
        rows=[
            {'type':'response_item','payload':{'type':'message','role':'user','content':[{'type':'input_text','text':'Найди доки'}]}},
            {'type':'response_item','payload':{'type':'function_call','name':'mcp__context7__query','call_id':'c1','arguments':'{"q":"x"}'}},
            {'type':'response_item','payload':{'type':'function_call_output','call_id':'c1','output':'result text'}},
            {'type':'event_msg','payload':{'type':'item_completed','item':{'type':'McpToolCall','id':'c1','server':'context7','tool':'query','status':'completed'}}}
        ]
        for r in rows:f.write(json.dumps(r)+'\n')
        p=Path(f.name)
    try:
        s=harness.codex_session(str(p))
        assert len(s['messages'])==1 and len(s['messages'][0]['calls'])==1 and s['usedMcp']['context7']==1
    finally:
        p.unlink(missing_ok=True)

def check_toml_toggle():
    orig_c=core.C
    with tempfile.TemporaryDirectory() as td:
        tp=Path(td)
        (tp/'config.toml').write_text(
            '[other]\n# [mcp_servers.context7]\nnote = "[mcp_servers.context7]"\n\n'
            "[plugins.'ponytail@ponytail']\nenabled = true\n\n"
            '[mcp_servers.context7]\ndesc = """\nenabled = true\n"""\ncommand = "cmd"\nargs = ["/c", "npx"]\n',
            encoding='utf-8')
        core.C=harness.C=tp
        try:
            core.toggle_codex({'kind':'plugin','target':'ponytail@ponytail','enabled':False})
            core.toggle_codex({'kind':'mcp','target':'context7','enabled':False})
            parsed=harness.tload(tp/'config.toml')
            assert parsed['other'].get('enabled') is None
            assert parsed['plugins']['ponytail@ponytail']['enabled'] is False
            assert parsed['mcp_servers']['context7']['enabled'] is False
            assert 'enabled = true' in parsed['mcp_servers']['context7']['desc']
            core.toggle_codex({'kind':'mcp','target':'context7','enabled':True})
            assert harness.tload(tp/'config.toml')['mcp_servers']['context7']['enabled'] is True
        finally:
            core.C=harness.C=orig_c

if __name__=='__main__':
    check_icons_integrity()
    check_dynamic_local_icon_and_security()
    check_secret_redaction()
    check_readonly_no_escalation()
    check_js_syntax()
    check_rpc()
    check_parser_adversarial()
    check_toml_toggle()
    print('ALL CHECKS PASSED')
