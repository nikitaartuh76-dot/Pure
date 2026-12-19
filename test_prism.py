"""Self-check for Prism backend, icons, chat parsing, TOML toggling, and JS syntax."""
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

def check_dynamic_local_icon():
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)/'custom-plugin'
        (d/'images').mkdir(parents=True)
        (d/'images'/'custom-logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>',encoding='utf-8')
        uri=icon_resolver.find_local_icon(d)
        assert uri.startswith('data:image/svg+xml;base64,'),f'Expected local SVG data URI, got {uri[:40]}'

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
    def rpc(seq,op,**kw):
        proc.stdin.write(json.dumps({'seq':seq,'op':op,**kw})+'\n');proc.stdin.flush()
        msg=json.loads(proc.stdout.readline())
        assert msg['seq']==seq and 'error' not in msg,msg
        return msg['result']
    try:
        lst=rpc(1,'list')
        assert isinstance(lst['sessions'],list) and len(lst['icons'])>=30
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
        if polled['snapshot']['messages']:
            assert any(c['tokens']>0 for m in polled['snapshot']['messages'] for c in m['calls'])
    finally:
        proc.stdin.close();proc.wait(timeout=5)

def check_synthetic_chat_tokens():
    with tempfile.NamedTemporaryFile('w',suffix='.jsonl',encoding='utf-8',delete=False) as f:
        rows=[
            {'type':'USER_INPUT','created_at':'2026-01-01T10:00:00Z','content':'<USER_REQUEST>\nНайди ошибку\n</USER_REQUEST>'},
            {'type':'PLANNER_RESPONSE','created_at':'2026-01-01T10:00:01Z','model':'gemini-pro','input_tokens':10000,'cache_read_tokens':2000,'tool_calls':[{'name':'run_command','args':{'CommandLine':'"pytest"','toolSummary':'"Запуск тестов"'}}]},
            {'type':'GENERIC','created_at':'2026-01-01T10:00:02Z','exit_code':0,'content':'3 passed'},
            {'type':'PLANNER_RESPONSE','created_at':'2026-01-01T10:00:03Z','model':'gemini-pro','input_tokens':500,'cache_read_tokens':12100,'tool_calls':[]}
        ]
        for r in rows:f.write(json.dumps(r)+'\n')
        p=Path(f.name)
    try:
        s=harness.agy_session(str(p))
        assert len(s['messages'])==1 and s['messages'][0]['text']=='Найди ошибку'
        assert len(s['messages'][0]['calls'])==1 and s['messages'][0]['calls'][0]['tokens']==600
    finally:
        p.unlink(missing_ok=True)

def check_toml_toggle():
    orig_c=core.C
    with tempfile.TemporaryDirectory() as td:
        tp=Path(td)
        (tp/'config.toml').write_text(
            '[plugins."ponytail@ponytail"]\nenabled = true\n\n[mcp_servers.context7]\ncommand = "cmd"\nargs = ["/c", "npx"]\n',
            encoding='utf-8')
        core.C=harness.C=tp
        try:
            core.toggle_codex({'kind':'plugin','target':'ponytail@ponytail','enabled':False})
            assert 'enabled = false' in (tp/'config.toml').read_text(encoding='utf-8')
            core.toggle_codex({'kind':'mcp','target':'context7','enabled':False})
            assert (tp/'config.toml').read_text(encoding='utf-8').count('enabled = false')==2
            core.toggle_codex({'kind':'mcp','target':'context7','enabled':True})
            assert 'enabled = true' in (tp/'config.toml').read_text(encoding='utf-8')
        finally:
            core.C=harness.C=orig_c

if __name__=='__main__':
    check_icons_integrity()
    check_dynamic_local_icon()
    check_js_syntax()
    check_rpc()
    check_synthetic_chat_tokens()
    check_toml_toggle()
    print('ALL CHECKS PASSED')
