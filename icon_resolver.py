"""Universal icon discovery: safe local plugin/skill assets + SSRF-safe cached brand/favicon fallback."""
import base64,hashlib,ipaddress,os,re,tempfile,threading,time,urllib.error,urllib.parse,urllib.request
from pathlib import Path

CACHE_DIR=Path(os.environ.get('LOCALAPPDATA') or Path.home())/'PrismInspector'/'icon-cache'
SKIP_DIRS={'node_modules','.git','dist','build','tests','__pycache__','third_party','venv','.venv'}
IMG_EXT={'.svg':'image/svg+xml','.png':'image/png','.webp':'image/webp','.ico':'image/x-icon','.jpg':'image/jpeg','.jpeg':'image/jpeg'}
RESERVED_WIN={'con','prn','aux','nul','com1','com2','com3','com4','com5','com6','com7','com8','com9','lpt1','lpt2','lpt3','lpt4','lpt5','lpt6','lpt7','lpt8','lpt9'}
ICON_NAME_RE=re.compile(r'(?:logo|icon|brand|mark|avatar|badge)',re.I)
HOST_RE=re.compile(r'^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$')
UNSAFE_SVG_RE=re.compile(rb'<\s*(?:script|foreignobject)\b|<!\s*(?:doctype|entity)\b|javascript\s*:|\bon[a-z]{2,20}\s*=',re.I)
BAD_SUFFIXES=('.localhost','.local','.internal','.lan','.corp','.home','.intranet','.test')
SLUG_ALIASES={
    'postgres':'postgresql','pg':'postgresql','github-mcp':'github','gitlab-mcp':'gitlab',
    'google-drive':'googledrive','gdrive':'googledrive','google-sheets':'googlesheets','gsheets':'googlesheets',
    'google-docs':'googledocs','google-calendar':'googlecalendar','gcal':'googlecalendar',
    'vscode':'visualstudiocode','k8s':'kubernetes','aws':'amazonaws','gcp':'googlecloud',
    'next':'nextdotjs','nextjs':'nextdotjs','node':'nodedotjs','nodejs':'nodedotjs',
    'playwright':'playwright','puppeteer':'puppeteer','chrome-devtools':'googlechrome','chrome':'googlechrome',
    'brave-search':'brave','hf':'huggingface','mongo':'mongodb','ms-excel':'microsoftexcel',
}
GENERIC_SKIP={'mcp','server','tools','app','plugin','skill','skills','rules','hooks','default','local','custom','core','helper','agent','agents','code','file','files','filesystem','memory','fetch','search','shell','terminal','bash','cmd','git','plan','hud','swarm'}

MEM={}
INFLIGHT=set()
LOCK=threading.Lock()

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise urllib.error.HTTPError(req.full_url,code,'Redirect blocked',headers,fp)

OPENER=urllib.request.build_opener(_NoRedirect())

def _mem_get(k,sig=None):
    with LOCK:
        hit=MEM.get(k)
        if hit is None:return None
        if sig is not None and hit[0]!=sig:return None
        return hit[1]

def _mem_set(k,sig,val):
    with LOCK:
        if len(MEM)>=256:
            for old in list(MEM)[:128]:MEM.pop(old,None)
        MEM[k]=(sig,val)

def _is_safe_svg(raw):
    low=raw[:400].lower()
    return b'<svg' in low and not UNSAFE_SVG_RE.search(raw)

def _safe_within(base,cand):
    try:
        if cand.is_symlink():return None
        rb=base.resolve(strict=True);rc=cand.resolve(strict=True)
        if str(rc).startswith('\\\\') or rc.stem.lower() in RESERVED_WIN:return None
        if not rc.is_relative_to(rb):return None
        return rc
    except (OSError,ValueError):return None

def to_data_uri(p,max_bytes=260_000):
    try:
        p=Path(p);ext=p.suffix.lower()
        if ext not in IMG_EXT or p.is_symlink() or p.stem.lower() in RESERVED_WIN:return ''
        st=p.stat()
        if not p.is_file() or st.st_size<=0 or st.st_size>max_bytes:return ''
        sig=(st.st_mtime_ns,st.st_size);k='f:'+str(p)
        hit=_mem_get(k,sig)
        if hit is not None:return hit
        raw=p.read_bytes()
        if ext=='.svg' and not _is_safe_svg(raw):val=''
        else:val=f'data:{IMG_EXT[ext]};base64,'+base64.b64encode(raw).decode('ascii')
        _mem_set(k,sig,val);return val
    except OSError:return ''

def find_local_icon(folder,meta=None,declared_only=False):
    """Scan any plugin or skill directory safely for its own icon/logo file."""
    if not folder:return ''
    try:
        d=Path(folder)
        if d.is_symlink() or not d.is_dir():return ''
        dsig=d.stat().st_mtime_ns
    except OSError:return ''
    meta=meta if isinstance(meta,dict) else {}
    iface=meta.get('interface') if isinstance(meta.get('interface'),dict) else {}
    declared=[meta.get(k) for k in ('logo','icon','icon_small','icon_large')]
    declared.extend(iface.get(k) for k in ('composerIcon','icon','logo','icon_small','icon_large'))
    icons=meta.get('icons')
    if isinstance(icons,list):
        declared.extend(i.get('src') for i in icons if isinstance(i,dict))
    for rel in declared:
        if not isinstance(rel,str) or not rel.strip():continue
        rp=Path(rel)
        if rp.is_absolute() or rp.drive or '..' in rp.parts or str(rel).startswith(('\\\\','//')):continue
        safe=_safe_within(d,d/rp)
        if safe:
            uri=to_data_uri(safe)
            if uri:return uri
    if declared_only:return ''
    mkey='dir:'+str(d)
    hit=_mem_get(mkey,dsig)
    if hit is not None:return hit
    cands=[];stem_hint=d.name.lower()
    def scan(cur,depth):
        try:entries=list(cur.iterdir())
        except OSError:return
        for e in entries:
            try:
                if e.is_symlink():continue
                if e.is_dir():
                    if depth<2 and e.name.lower() not in SKIP_DIRS:scan(e,depth+1)
                elif e.suffix.lower() in IMG_EXT:
                    nm=e.name.lower()
                    if ICON_NAME_RE.search(nm) or stem_hint in nm:
                        sz=e.stat().st_size
                        if sz>260_000 or sz<80:continue
                        score=(40 if e.suffix.lower()=='.svg' else 25 if e.suffix.lower()=='.png' else 10)
                        if ICON_NAME_RE.search(nm):score+=30
                        if 'dark' in nm:score-=15
                        if 'light' in nm:score+=8
                        if depth<=1:score+=10
                        if sz<40_000:score+=10
                        cands.append((score,-sz,e))
            except OSError:continue
    scan(d,0)
    cands.sort(reverse=True)
    uri=''
    for _,_,e in cands:
        safe=_safe_within(d,e)
        if safe:
            uri=to_data_uri(safe)
            if uri:break
    _mem_set(mkey,dsig,uri);return uri

def public_domain(url):
    if not url or not str(url).startswith(('http://','https://')):return ''
    host=(urllib.parse.urlparse(str(url)).hostname or '').lower().rstrip('.')
    if not host or host=='localhost' or host.endswith(BAD_SUFFIXES):return ''
    try:
        ipaddress.ip_address(host);return ''
    except ValueError:pass
    if not HOST_RE.fullmatch(host):return ''
    parts=host.split('.')
    if len(parts)<2:return ''
    root='.'.join(parts[-2:])
    if root in ('github.com','githubusercontent.com','npmjs.com','pypi.org'):return ''
    return host

def brand_slug(name):
    raw=re.sub(r'^mcp__','',str(name or '').lower()).split(':')[-1].strip()
    raw=re.sub(r'[^a-z0-9-]+','-',raw).strip('-')
    if raw in SLUG_ALIASES:return SLUG_ALIASES[raw]
    for k,v in SLUG_ALIASES.items():
        if raw.startswith(k+'-') or raw.endswith('-'+k):return v
    if not raw or raw in GENERIC_SKIP or len(raw)<3 or len(raw)>28:return ''
    slug=raw.replace('-','')
    return slug if re.fullmatch(r'[a-z0-9]+',slug) else ''

def _atomic_write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(data);tname=tmp.name
    try:os.replace(tname,path)
    finally:Path(tname).unlink(missing_ok=True)

def _fetch_worker(cache_key,slug,domain):
    try:
        CACHE_DIR.mkdir(parents=True,exist_ok=True)
        urls=[]
        if slug:urls.append((f'https://cdn.simpleicons.org/{urllib.parse.quote(slug,safe="")}', '.svg'))
        if domain:urls.append((f'https://www.google.com/s2/favicons?domain={urllib.parse.quote(domain,safe="")}&sz=64', '.png'))
        got_404=False;deadline=time.monotonic()+4.0
        for u,ext in urls:
            if time.monotonic()>deadline:break
            try:
                req=urllib.request.Request(u,headers={'User-Agent':'PrismInspector/1.0'})
                with OPENER.open(req,timeout=1.8) as resp:
                    if resp.status!=200:continue
                    data=resp.read(90_001)
                    if len(data)<80 or len(data)>90_000:continue
                    if ext=='.svg' and not _is_safe_svg(data):continue
                    if ext=='.png' and not data.startswith(b'\x89PNG'):continue
                    _atomic_write(CACHE_DIR/(cache_key+ext),data)
                    with LOCK:MEM.pop('rc:'+cache_key,None)
                    return
            except urllib.error.HTTPError as e:
                if e.code==404:got_404=True
            except (urllib.error.URLError,TimeoutError,OSError):continue
        ttl=7*86400 if got_404 else 900
        _atomic_write(CACHE_DIR/(cache_key+'.miss'),f'{int(time.time()+ttl)}'.encode('ascii'))
    except OSError:pass
    finally:
        with LOCK:INFLIGHT.discard(cache_key)

def resolve_remote_icon(name,url='',homepage=''):
    """Return cached data URI immediately, or queue non-blocking background fetch for external brands."""
    slug=brand_slug(name)
    domain=public_domain(url) or public_domain(homepage)
    if not slug and not domain:return ''
    cache_key=hashlib.sha256(f'{slug}|{domain}'.encode()).hexdigest()[:14]
    mkey='rc:'+cache_key
    hit=_mem_get(mkey)
    if hit is not None:return hit
    for ext in ('.svg','.png'):
        p=CACHE_DIR/(cache_key+ext)
        if p.is_file():
            uri=to_data_uri(p)
            if uri:_mem_set(mkey,0,uri);return uri
    if os.getenv('PRISM_REMOTE_ICONS') != '1':return ''
    miss=CACHE_DIR/(cache_key+'.miss')
    if miss.is_file():
        try:
            exp=float(miss.read_text(encoding='utf-8').strip() or 0)
            if time.time()<exp:_mem_set(mkey,0,'');return ''
        except (OSError,ValueError):pass
    with LOCK:
        if cache_key not in INFLIGHT and len(INFLIGHT)<6:
            INFLIGHT.add(cache_key)
            threading.Thread(target=_fetch_worker,args=(cache_key,slug,domain),daemon=True).start()
    return ''
