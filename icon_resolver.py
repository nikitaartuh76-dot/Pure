"""Universal icon discovery: local plugin/skill assets + privacy-safe disk-cached brand/favicon fallback."""
import base64,hashlib,os,re,threading,time,urllib.request,urllib.error
from pathlib import Path
from urllib.parse import urlparse

CACHE_DIR=Path(os.environ.get('LOCALAPPDATA') or Path.home())/'PrismInspector'/'icon-cache'
SKIP_DIRS={'node_modules','.git','dist','build','tests','__pycache__','third_party','venv','.venv'}
IMG_EXT={'.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.ico':'image/x-icon','.jpg':'image/jpeg','.jpeg':'image/jpeg'}
ICON_NAME_RE=re.compile(r'(?:logo|icon|brand|mark|avatar|badge)',re.I)
SLUG_ALIASES={
    'postgres':'postgresql','pg':'postgresql','github-mcp':'github','gitlab-mcp':'gitlab',
    'google-drive':'googledrive','gdrive':'googledrive','google-sheets':'googlesheets','gsheets':'googlesheets',
    'google-docs':'googledocs','google-calendar':'googlecalendar','gcal':'googlecalendar',
    'vscode':'visualstudiocode','k8s':'kubernetes','aws':'amazonaws','gcp':'googlecloud',
    'next':'nextdotjs','nextjs':'nextdotjs','node':'nodedotjs','nodejs':'nodedotjs',
    'playwright':'playwright','puppeteer':'puppeteer','chrome-devtools':'googlechrome','chrome':'googlechrome',
    'brave-search':'brave','hf':'huggingface','mongo':'mongodb','ms-excel':'microsoftexcel',
    'spreadsheets':'microsoftexcel','documents':'microsoftword','docx':'microsoftword',
    'presentations':'microsoftpowerpoint','pdf':'adobeacrobatreader','browser':'googlechrome',
}
GENERIC_SKIP={'mcp','server','tools','app','plugin','skill','skills','rules','hooks','default','local','custom','core','helper','agent','agents','code','file','files','filesystem','memory','fetch','search','shell','terminal','bash','cmd','git','plan','hud','swarm'}

MEM={}
INFLIGHT=set()
LOCK=threading.Lock()

def to_data_uri(p,max_bytes=260_000):
    key=str(p)
    if key in MEM:return MEM[key]
    val=''
    try:
        p=Path(p);ext=p.suffix.lower()
        if p.is_file() and ext in IMG_EXT and p.stat().st_size<=max_bytes:
            val=f'data:{IMG_EXT[ext]};base64,'+base64.b64encode(p.read_bytes()).decode('ascii')
    except OSError:pass
    MEM[key]=val;return val

def find_local_icon(folder,meta=None):
    """Scan any plugin or skill directory dynamically for its own icon/logo file."""
    if not folder:return ''
    d=Path(folder)
    if not d.is_dir():return ''
    mkey='dir:'+str(d)
    if mkey in MEM:return MEM[mkey]
    meta=meta or {}
    explicit=[]
    iface=meta.get('interface') if isinstance(meta.get('interface'),dict) else {}
    for rel in (meta.get('logo'),meta.get('icon'),iface.get('composerIcon'),iface.get('icon'),iface.get('logo')):
        if isinstance(rel,str) and rel.strip():explicit.append(d/rel.lstrip('./\\'))
    for p in explicit:
        uri=to_data_uri(p)
        if uri:MEM[mkey]=uri;return uri
    # Dynamic shallow walk (depth <= 2) so ANY user's custom plugin or skill icon is found
    cands=[]
    stem_hint=d.name.lower()
    def scan(cur,depth):
        try:entries=list(cur.iterdir())
        except OSError:return
        for e in entries:
            if e.is_dir():
                if depth<2 and e.name.lower() not in SKIP_DIRS:scan(e,depth+1)
            elif e.suffix.lower() in IMG_EXT:
                nm=e.name.lower()
                if ICON_NAME_RE.search(nm) or stem_hint in nm or cur.name.lower() in ('assets','icons','images','img','.claude-plugin','.codex-plugin'):
                    try:sz=e.stat().st_size
                    except OSError:continue
                    if sz>260_000 or sz<80:continue
                    score=0
                    if e.suffix.lower()=='.svg':score+=40
                    elif e.suffix.lower()=='.png':score+=25
                    if ICON_NAME_RE.search(nm):score+=30
                    if 'dark' in nm:score-=15
                    if 'light' in nm:score+=8
                    if depth<=1:score+=10
                    if sz<40_000:score+=10
                    cands.append((score,-sz,e))
    scan(d,0)
    cands.sort(reverse=True)
    uri=to_data_uri(cands[0][2]) if cands else ''
    MEM[mkey]=uri;return uri

def public_domain(url):
    if not url or not str(url).startswith(('http://','https://')):return ''
    host=(urlparse(str(url)).hostname or '').lower()
    if not host or host in ('localhost','127.0.0.1','0.0.0.0') or host.endswith(('.local','.internal','.lan')):return ''
    if re.fullmatch(r'\d+(?:\.\d+){3}',host):return ''
    parts=host.split('.')
    if len(parts)>=2:
        root='.'.join(parts[-2:])
        if root in ('github.com','githubusercontent.com','npmjs.com','pypi.org'):return ''
        return root
    return host

def brand_slug(name):
    raw=re.sub(r'^mcp__','',str(name or '').lower()).split(':')[-1].strip()
    raw=re.sub(r'[^a-z0-9-]+','-',raw).strip('-')
    if raw in SLUG_ALIASES:return SLUG_ALIASES[raw]
    for k,v in SLUG_ALIASES.items():
        if raw.startswith(k+'-') or raw.endswith('-'+k):return v
    if not raw or raw in GENERIC_SKIP or len(raw)<3 or len(raw)>28:return ''
    return raw.replace('-','')

def _fetch_worker(cache_key,slug,domain):
    try:
        CACHE_DIR.mkdir(parents=True,exist_ok=True)
        urls=[]
        if slug:urls.append((f'https://cdn.simpleicons.org/{slug}','.svg'))
        if domain:urls.append((f'https://www.google.com/s2/favicons?domain={domain}&sz=64','.png'))
        for u,ext in urls:
            try:
                req=urllib.request.Request(u,headers={'User-Agent':'PrismInspector/1.0'})
                with urllib.request.urlopen(req,timeout=2.0) as resp:
                    if resp.status!=200:continue
                    data=resp.read(90_000)
                    if ext=='.svg' and b'<svg' not in data[:300].lower():continue
                    if ext=='.png' and not data.startswith(b'\x89PNG'):continue
                    if len(data)<80:continue
                    (CACHE_DIR/(cache_key+ext)).write_bytes(data)
                    MEM.pop('rc:'+cache_key,None)
                    return
            except (urllib.error.URLError,TimeoutError,OSError):continue
        (CACHE_DIR/(cache_key+'.miss')).write_text(str(int(time.time())),encoding='utf-8')
    finally:
        with LOCK:INFLIGHT.discard(cache_key)

def resolve_remote_icon(name,url='',homepage=''):
    """Return cached data URI immediately, or queue non-blocking background fetch for unknown external brands."""
    slug=brand_slug(name)
    domain=public_domain(url) or public_domain(homepage)
    if not slug and not domain:return ''
    cache_key=hashlib.sha256(f'{slug}|{domain}'.encode()).hexdigest()[:14]
    mkey='rc:'+cache_key
    if mkey in MEM:return MEM[mkey]
    for ext in ('.svg','.png'):
        p=CACHE_DIR/(cache_key+ext)
        if p.is_file():
            uri=to_data_uri(p);MEM[mkey]=uri;return uri
    miss=CACHE_DIR/(cache_key+'.miss')
    if miss.is_file():
        try:
            if time.time()-float(miss.read_text(encoding='utf-8').strip() or 0)<7*86400:
                MEM[mkey]='';return ''
        except ValueError:pass
    with LOCK:
        if cache_key not in INFLIGHT and len(INFLIGHT)<6:
            INFLIGHT.add(cache_key)
            threading.Thread(target=_fetch_worker,args=(cache_key,slug,domain),daemon=True).start()
    return ''
