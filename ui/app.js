const $=s=>document.querySelector(s)
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
let lang=(navigator.language||'').toLowerCase().startsWith('ru')?'ru':'en'
let lastDockRaw='Свободно'
const isEn=()=>lang==='en'
const L=(ru,en)=>lang==='en'?en:ru
const LOCALE=()=>lang==='en'?'en-US':'ru-RU'
const num=n=>n==null?'—':Math.round(n).toLocaleString(LOCALE())
const shortTok=n=>n==null?'—':n>=1000?(n/1000).toFixed(n>=10000?0:1).replace('.0','')+'k':String(n)
const relTime=t=>{if(!t)return '';const d=typeof t==='number'?new Date(t*1000):new Date(t);return isNaN(d)?'':d.toLocaleString(LOCALE(),{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}
const host=x=>chrome.webview.postMessage(x)
const SAFE_LOGO_RE=/^data:image\/(?:png|jpeg|webp|x-icon|svg\+xml);base64,[A-Za-z0-9+/=]+$/

const FACT_KEY_EN={
  'Область':'Scope','Назначение':'Purpose','Файл':'File','Текст навыка':'Skill text','Источник':'Source',
  'Фрагмент':'Snippet','Тип события':'Event type','Инструмент':'Tool','Обвязка':'Wrapper','Результат':'Result',
  'Связь':'Matching','Оценка':'Estimate','Время':'Time','Сервер':'Server','Метод':'Method','Библиотека':'Library',
  'Параметры':'Params','Запрос':'Query','Домен':'Domain','Задача':'Task','Роль':'Role','Модель':'Model',
  'Команда':'Command','Папка':'Directory','Действие':'Action','Запрошено':'Requested','Смещение':'Offset',
  'Лимит':'Limit','Для записи':'Write size','Файлы патча':'Patch files','Объём':'Volume','В запросе':'In request',
  'Ошибка ответа':'Error','Идентификатор':'ID','Состояние':'Status','Ответ':'Response','Блоки ответа':'Response blocks',
  'В ответе':'In response','Первые записи':'First entries','Всего по данным сервиса':'Service total',
  'Код выхода':'Exit code','Длительность':'Duration','До ответа':'Time to response','Вывод в логе':'Logged output',
  'Отчёт тестов':'Test summary','Фрагмент ответа':'Response snippet','Пути в запросе':'Requested paths',
  'Событие':'Event','Журнал':'Log'
}
const PHRASE_EN={
  'Глобальное (ваше)':'Global (yours)','Глобальный':'Global','Глобальная':'Global',
  'Общий ~/.agents':'Shared ~/.agents','Встроен в Antigravity':'Built into Antigravity',
  'Встроен в Codex':'Built into Codex','Системный Codex':'System Codex','Ваш конфиг':'Your config',
  'Проект':'Project','Встроенный':'Built-in','Встроенная':'Built-in','Из проекта':'Project',
  'Вручную':'Manual','Приблизительный лимит':'Estimated limit','Лимит из журнала':'From log',
  'Запуск тестов':'Run tests','Сборка проекта':'Build project','Проверка состояния Git':'Git status',
  'Просмотр изменений Git':'Git diff','Поиск по тексту':'Text search','Чтение файла':'Read file',
  'Показаны первые 50 замен':'Showing first 50 edits','Часть полей сокращена источником':'Some fields were truncated by source',
  'Текущая сессия':'Current session','Без активного чата (только конфиг на диске)':'No active chat (disk config only)',
  'Сжатие контекста':'Context compaction','Системное сообщение':'System message','Ошибка выполнения':'Execution error',
  'Состав окна до этой точки мог измениться':'Context before this point may have changed',
  'Событие Antigravity · SYSTEM_MESSAGE':'Antigravity event · SYSTEM_MESSAGE',
  'Инструкция в журнале':'Instruction in log','Системная ошибка шага':'System step error',
  'Выполнение кода обвязки':'Wrapper code execution','Ожидание результата операции':'Waiting for operation result',
  'Выполнение JavaScript':'Run JavaScript','Изменение файлов по патчу':'Apply file patch',
  'Уведомление пользователя':'User notification','Запрос уточнения у пользователя':'User input request',
  'Поиск информации в интернете':'Web search','Управление задачей':'Task management',
  'Отправка сообщения':'Send message','Планирование действия':'Schedule action',
  'Обновление плана':'Update plan','Обновление текущей цели':'Update focus',
  'Просмотр содержимого папки':'List directory','Поиск текста в файлах':'Search text in files',
  'Поиск файлов по шаблону':'Find files by glob','Поиск текста по выражению':'Search text by pattern',
  'Обновление списка задач':'Update todo list','Загрузка страницы':'Fetch web page',
  'Передача ввода запущенному процессу':'Write stdin to process','Инструмент харнесса':'Harness tool',
  'Запуск субагента':'Invoke subagent','Настройка субагента':'Configure subagent','Команда терминала':'Terminal command',
  'Изменение файла':'Edit file','Запись файла':'Write file','Поиск в интернете':'Web search',
  'Системные инструкции Codex':'Codex system instructions','Контекст приложения Codex':'Codex app context',
  'Инструкции AGENTS.md':'AGENTS.md instructions','В журнале модели':'In model log','До сжатия · архив':'Before compaction · archive',
  'Краткие описания SKILL.md на диске':'SKILL.md summaries on disk','Подключённые серверы и их инструменты':'Connected servers & tools',
  'Оценка по первому запросу в журнале':'Estimated from first turn in log'
}
function trText(s){
  if(!isEn()||!s)return String(s??'')
  const str=String(s)
  if(PHRASE_EN[str])return PHRASE_EN[str]
  return str
    .replace(/^Плагин /,'Plugin ')
    .replace(/^Проект · /,'Project · ')
    .replace(/^Чат · /,'Chat · ')
    .replace(/^Чат \(/,'Chat (')
    .replace(/^Инструменты: /,'Tools: ')
    .replace(/^Каталог навыков \((\d+)\)$/,'Skills catalog ($1)')
    .replace(/^Схемы MCP-серверов \((\d+)\)$/,'MCP server schemas ($1)')
    .replace(/^Системный промпт и инструменты /,'System prompt & tools · ')
    .replace(/^Строки /,'Lines ')
    .replace(/^Элементов в списке: /,'Items: ')
    .replace(/(\d+)\s+строк\s*·\s*(\d+)\s+симв\.$/,'$1 lines · $2 chars')
    .replace(/\s+строк$/,' lines')
    .replace(/\s+симв\.$/,' chars')
    .replace(/\s+с$/,' s')
    .replace(/ · на диске$/,' · on disk')
    .replace(/^В журнале модели · /,'In model log · ')
    .replace(/^До сжатия · архив · /,'Before compaction · archive · ')
    .replace(/^Глобальный · /,'Global · ')
    .replace(/^Глобальная · /,'Global · ')
    .replace(/^Встроенный · /,'Built-in · ')
    .replace(/^Встроенная · /,'Built-in · ')
    .replace(/^Из проекта · /,'Project · ')
    .replace(/ · Плагин /g,' · Plugin ')
    .replace(/ · Проект · /g,' · Project · ')
    .replace(/ · Общий ~\/\.agents/g,' · Shared ~/.agents')
    .replace(/ · Встроен в Antigravity/g,' · Built into Antigravity')
    .replace(/ · Встроен в Codex/g,' · Built into Codex')
    .replace(/ · Системный Codex/g,' · System Codex')
    .replace(/ · Глобальное \(ваше\)/g,' · Global (yours)')
    .replace(/ · Ваш конфиг/g,' · Your config')
}
function trDock(raw){
  if(!isEn())return raw
  if(raw==='Свободно')return 'Free'
  if(raw.startsWith('Рядом: '))return 'Docked: '+raw.slice(7)
  return raw
}
function applyChromeLang(){
  document.documentElement.lang=lang
  const lb=$('#langBtn')
  if(lb){lb.textContent=lang.toUpperCase();lb.title=isEn()?'Switch to Russian':'Переключить на английский'}
  $('#dock').textContent=trDock(lastDockRaw)
  $('#dock').title=L('Привязка к активному окну агента','Dock next to active agent window')
  $('#pin').title=L('Поверх всех окон','Always on top')
  $('#wide').title=L('Широкий / компактный режим','Wide / compact mode')
  $('#mini').title=L('Свернуть в мини-индикатор','Collapse to mini bar')
  $('#close').title=L('Закрыть','Close')
  $('#reload').title=L('Обновить данные (F5)','Refresh (F5)')
  $('#miniExpand').title=L('Раскрыть Prism','Expand Prism')
  $('#resizeGrip').title=L('Изменить размер окна','Resize window')
  $('#dlgCancel').textContent=L('Отмена','Cancel')
  document.querySelectorAll('#miniBar .grip').forEach(el=>el.title=L('Перетащить','Drag'))
  document.querySelectorAll('header .grip').forEach(el=>el.title=L('Перетащить окно','Drag window'))
}

let ICONS={}
const KIND_ICON={
  plan:'list-checks',environment:'square-terminal',developer:'code-xml',schema:'braces',catalog:'list-tree',rule:'book-marked',skill:'sparkles',plugin:'puzzle',mcp:'plug',hook:'webhook',
  cmd:'terminal',file_read:'scan-text',file_edit:'file-diff',search:'text-search',
  agent:'bot-message-square',tool:'workflow',memory:'brain',compact:'archive',error:'circle-alert',system:'cpu'
}
const APP_ICON={Codex:'brand-openai',Antigravity:'brand-gemini','Claude Code':'brand-claude'}
const ic=(name,size=16)=>`<span class="ic" style="width:${size}px;height:${size}px">${ICONS[name]||''}</span>`

function brandFor(item){
  let key=''
  if(item.kind==='cmd'){
    const cmd=item.facts?.['Команда']||item.name||''
    key=(cmd.match(/^\s*([a-z0-9._-]+)(?=\s|$)/i)?.[1]||'').replace(/\.exe$/i,'')
  }else if(['mcp','plugin','skill'].includes(item.kind))key=String(item.name).split(' · ')[0]
  key=key.toLowerCase().replace(/^mcp__|[-_]mcp$/g,'')
  const aliases={node:'nodedotjs',node_repl:'nodedotjs',python3:'python',npx:'npm',postgres:'postgresql',
    psql:'postgresql',sqlite3:'sqlite',kubectl:'kubernetes',cargo:'rust','google-drive':'googledrive',
    'chrome-devtools':'googlechrome',tsc:'typescript',gh:'github',pip:'pypi',pip3:'pypi'}
  const icon='brand-'+(aliases[key]||key)
  return Object.hasOwn(ICONS,icon)?icon:''
}
function renderTile(item,cls,icSize=16){
  const brand=brandFor(item)
  if(brand&&(!item.logo||item.inheritedLogo))return `<span class="${cls} original">${ic(brand,icSize+5)}</span>`
  if(typeof item.logo==='string'&&SAFE_LOGO_RE.test(item.logo))return `<span class="${cls}"><img src="${esc(item.logo)}" alt=""></span>`
  let k=item.kind==='mcp'?'brand-modelcontextprotocol':KIND_ICON[item.kind]||'wrench'
  if(item.kind==='rule'&&item.ruleScope==='project')k='folder-git-2'
  else if(item.kind==='rule'&&item.ruleScope==='plugin')k='scroll-text'
  return `<span class="${cls} t-${esc(item.kind)}">${ic(k,icSize)}</span>`
}

const ORIGIN_KINDS=new Set(['plugin','skill','rule','mcp','hook'])
function originBadge(x){
  if(!x?.origin||!ORIGIN_KINDS.has(x.kind))return ''
  const lbl=isEn()?(x.origin==='project'?'Project':x.origin==='builtin'?'Built-in':'Global')
    :(x.originLabel||(x.origin==='project'?'Из проекта':x.origin==='builtin'?(x.kind==='rule'?'Встроенная':'Встроенный'):(x.kind==='rule'?'Глобальная':'Глобальный')))
  return `<span class="origin-tag origin-${esc(x.origin)}">${esc(lbl)}</span>`
}

const lastHtml=new WeakMap()
function setIfChanged(el,html){
  if(lastHtml.get(el)!==html){el.innerHTML=html;lastHtml.set(el,html)}
}

let seq=0,pending={},toastTimer,pointerDown=false,deferredSnap=null
let sessions=[],running={},app='Antigravity',rep=null,loadErr=''
let tab='chat',invCat='all',invQuery='',sessQuery='',instOpen=false
let expandedMsgs=new Set(),collapsedTools=new Set(),msgFilter={}
const openCalls=new Set(), rawCalls=new Set()
let overlay=null,dirty=false,editState=null,followApp=false,serial=0

const msgKey=(m,i)=>`${i}:${m.time||''}:${String(m.text??'').slice(0,32)}`
function clearMsgState(){openCalls.clear();rawCalls.clear();findOpen=false;findText="";expandedMsgs.clear();collapsedTools.clear();msgFilter={}}

window.addEventListener('pointerdown',()=>{pointerDown=true},true)
const releasePtr=()=>{
  pointerDown=false
  if(deferredSnap&&!dirty&&!overlay){
    const ds=deferredSnap;deferredSnap=null
    if(ds.serial===serial&&ds.app===app){
      if(rep&&ds.snap.id!==rep.id)clearMsgState()
      rep=ds.snap;draw(true)
    }
  }
}
window.addEventListener('pointerup',releasePtr,true)
window.addEventListener('pointercancel',releasePtr,true)
window.addEventListener('blur',()=>{pointerDown=false})

function toast(msg){
  $('#toast').textContent=msg
  clearTimeout(toastTimer)
  toastTimer=setTimeout(()=>$('#toast').textContent='',4000)
}
function api(op,data={}){
  return new Promise((resolve,reject)=>{
    const id=++seq
    const t=setTimeout(()=>{if(pending[id]){delete pending[id];reject(Error(L('Таймаут ответа от бэкенда','Backend response timeout')))}},25000)
    pending[id]={resolve:v=>{clearTimeout(t);resolve(v)},reject:e=>{clearTimeout(t);reject(e)}}
    chrome.webview.postMessage({seq:id,op,...data})
  })
}
window.onunhandledrejection=e=>toast(e.reason?.message||String(e.reason))

chrome.webview.addEventListener('message',({data:m})=>{
  if(!m||typeof m!=='object')return
  if(m.hidden!==undefined){hostHidden=m.hidden;return}
  if(m.backendExited){toast(L('Бэкенд Prism завершился. Перезапустите приложение.','Prism backend exited. Please restart the app.'));return}
  if(m.dock!==undefined){
    lastDockRaw=m.dock
    $('#dock').textContent=trDock(m.dock)
    followApp=m.dock!=='Свободно'
    $('#dock').classList.toggle('on',followApp)
    if(followApp&&m.activeApp&&m.activeApp!==app&&!dirty&&!overlay&&!$('#dlg').open)switchApp(m.activeApp)
    return
  }
  const h=pending[m.seq];delete pending[m.seq]
  if(h)m.error?h.reject(Error(m.error)):h.resolve(m.result)
})

function setupChromeIcons(){
  document.querySelectorAll('span.grip').forEach(el=>el.innerHTML=ic('grip-vertical',17))
  $('#resizeGrip').innerHTML=ic('move-diagonal-2',14)
  const map={pin:'pin',wide:'maximize-2',mini:'minus',close:'x',reload:'refresh-cw'}
  for(const [id,name] of Object.entries(map)){
    const b=$('#'+id);b.innerHTML=ic(name,15)
    b.onclick=()=>{
      if(id==='reload')return refresh(true)
      if(id==='pin'||id==='wide')b.classList.toggle('on')
      host(id)
    }
  }
}
$('#resizeGrip').onmousedown=e=>{
  if(e.button===0){e.preventDefault();pointerDown=false;host('resize')}
}
for(const sel of ['header','.nav-bar','#miniBar']){
  $(sel).addEventListener('mousedown',e=>{
    if(e.button!==0||e.target.closest('button,input,select,a'))return
    e.preventDefault();pointerDown=false;host('drag')
  })
}
$('#dock').onclick=()=>host('dock')
$('#miniExpand').onclick=()=>host('unfold')
$('#langBtn').onclick=()=>{
  lang=lang==='ru'?'en':'ru'
  applyChromeLang()
  draw(true)
  api('set_lang',{lang}).catch(()=>{})
}
$('#appTabs').addEventListener('click',e=>{
  const b=e.target.closest('[data-app]')
  if(b&&b.dataset.app!==app)switchApp(b.dataset.app)
})
$('#navSeg').addEventListener('click',async e=>{
  const b=e.target.closest('[data-nav]')
  if(!b)return
  if(!await guardDirty())return
  overlay=null;editState=null;tab=b.dataset.nav;draw()
})

function askDialog({title,note='',diff='',inputVal=null,okText=L('Сохранить','Save')}){
  const d=$('#dlg')
  if(d.open)d.close('')
  $('#dlgTitle').textContent=title
  $('#dlgNote').textContent=note
  $('#dlgOk').textContent=okText
  $('#dlgBody').innerHTML=diff?`<pre>${esc(diff)}</pre>`:inputVal!=null?`<input id="dlgInput" type="number" min="4000" max="10000000" step="1000" value="${esc(inputVal)}" required>`:''
  d.returnValue='';d.showModal()
  if(inputVal!=null)setTimeout(()=>$('#dlgInput')?.select(),20)
  return new Promise(done=>{
    d.onclose=()=>done(d.returnValue==='ok'?(inputVal!=null?$('#dlgInput').value:true):false)
    $('#dlgCancel').onclick=()=>d.close('')
  })
}

async function guardDirty(){
  if(!dirty)return true
  const discard=await askDialog({title:L('Отменить несохранённые правки?','Discard unsaved changes?'),note:editState?.path||'',okText:L('Отменить','Discard')})
  if(!discard)return false
  dirty=false;host('clean');return true
}

function renderHeader(){
  const apps=['Codex','Antigravity','Claude Code']
  setIfChanged($('#appTabs'),apps.map(a=>`<button class="app-btn ${a===app?'active':''}" title="${esc(a)}" data-app="${esc(a)}">
    ${ic(APP_ICON[a],13)}<span>${esc(a)}</span><i class="dot ${running[a]?'live':''}"></i>
  </button>`).join(''))

  const invTotal=rep?Object.values(rep.inv).reduce((s,v)=>s+v.length,0):0
  const sessCnt=sessions.filter(s=>s.app===app).length
  const navs=[
    ['chat','message-square',L('Лента чата','Timeline'),rep?.messages?.filter(x=>x.text).length||''],
    ['connected','layers',L('Подключено','Connected'),invTotal||''],
    ['sessions','folder-open',L('Чаты','Chats'),sessCnt||'']
  ]
  setIfChanged($('#navSeg'),navs.map(([id,ico,lbl,cnt])=>`<button class="seg-btn ${tab===id&&!overlay?'active':''}" data-nav="${id}">
    ${ic(ico,14)}<span>${lbl}</span>${cnt!==''?`<span class="seg-cnt">${cnt}</span>`:''}
  </button>`).join(''))

  $('#cwdFoot').textContent=rep?.cwd?rep.cwd:`${app} · ${L('глобальная конфигурация','global configuration')}`
  $('#miniDot').className='dot '+(running[app]?'live':'')
  $('#miniApp').textContent=app
  const pct=rep?.ctx?.pct
  $('#miniStat').textContent=pct!=null?(rep.ctx.guess?'≈':'')+(pct>999?'>999%':pct+'%'):'—'
  $('#miniStat').style.color=pct>=85?'var(--rose)':pct>=60?'var(--amber)':'var(--blue)'
}

function quotaPills(quotas){
  const out=[]
  for(const q of Object.values(quotas||{})){
    if(!q||!q.resets_at||q.resets_at*1000<Date.now()||!Number.isFinite(q.used_percent))continue
    const left=Math.max(0,Math.round(100-q.used_percent))
    const lbl=q.window_minutes===300?L('Квота 5ч','5h quota'):q.window_minutes===10080?L('Неделя','Weekly'):L('Квота','Quota')
    out.push(`<span class="meta-pill">${ic('clock',12)}${lbl}: <b>${left}%</b></span>`)
  }
  return out.join('')
}

function renderSessionBanner(){
  const s=rep.session||{},cnt=rep.messages?.filter(m=>m.text).length||0
  return `<div class="sess-banner">
    <div class="sess-info">
      <div class="sess-kicker">${ic(APP_ICON[app],11)} ${L('Выбранный чат','Selected chat')} · ${esc(app)} ${s.time?'· '+relTime(s.time):cnt?`· ${cnt} ${L('сообщ.','msgs')}`:''}</div>
      <div class="sess-name">${esc(trText(s.title)||L('Без активного чата','No active chat'))}</div>
      <div class="sess-path">${ic('folder-open',12)}<span class="cut">${esc(rep.cwd||L('Без папки проекта','No project folder'))}</span></div>
    </div>
    <button class="sess-switch" data-jump-sess="1">${L('Сменить','Switch')} ${ic('chevron-down',13)}</button>
  </div>`
}

function renderContextHero(){
  const c=rep.ctx||{},limit=c.limit||1
  const base=c.base||0
  const used=c.used??0
  const chatTok=c.used!=null?Math.max(0,c.used-base):0
  const freeTok=Math.max(0,limit-used)
  const pct=c.pct!=null?c.pct:Math.min(100,Math.round(base/limit*100))
  const basePct=Math.round(base/limit*100)
  const chatPct=c.used!=null?Math.max(0,pct-basePct):0
  const freePct=Math.max(0,100-pct)
  const baseFrac=Math.min(1,base/limit)
  const chatFrac=Math.min(1-baseFrac,chatTok/limit)

  const R=39,C=2*Math.PI*R
  const baseLen=(C*baseFrac).toFixed(1)
  const chatLen=(C*chatFrac).toFixed(1)
  const chatOff=(-C*baseFrac).toFixed(1)
  const chatStroke=pct>=85?'#e11d48':pct>=60?'#f59e0b':'#10b981'
  const pctCls=(pct>=85?'bad':pct>=60?'warn':'')+(pct>=100?' sm':'')
  const pctText=c.pct!=null?(c.guess?'≈':'')+(c.pct>999?'>999%':c.pct+'%'):'—'
  const cachePct=c.used&&c.cached!=null?Math.round(c.cached/c.used*100):null

  return `<div class="ctx-hero full">
    <div class="ctx-top">
      <div class="ring-box" title="${L('Синий — оценка объёма известных инструкций, бирюзовый — диалог и результаты вызовов. Пропорции приблизительны.','Blue — estimated base instructions; green — dialogue and tool outputs. Proportions are approximate.')}">
        <svg viewBox="0 0 96 96">
          <circle cx="48" cy="48" r="${R}" fill="none" stroke="#e2e8f6" stroke-width="8"/>
          ${base>0?`<circle cx="48" cy="48" r="${R}" fill="none" stroke="#2563eb" stroke-width="8" stroke-linecap="round"
            stroke-dasharray="${baseLen} ${C.toFixed(1)}"/>`:''}
          ${chatTok>0?`<circle cx="48" cy="48" r="${R}" fill="none" stroke="${chatStroke}" stroke-width="8" stroke-linecap="round"
            stroke-dasharray="${chatLen} ${C.toFixed(1)}" stroke-dashoffset="${chatOff}"/>`:''}
        </svg>
        <div class="ring-center">
          <span class="ring-pct ${pctCls}">${pctText}</span>
          <span class="ring-lbl">${c.pct!=null?L('занято','used'):L('нет замера','no data')}</span>
        </div>
      </div>
      <div class="ctx-summary">
        <div class="ctx-title-row">
          <div class="ctx-total" title="${esc(trText(c.limitSource||''))}">${c.used!=null?num(used):'—'} <span>${L('из','of')} ${c.guess?'≈':''}${num(limit)} ${L('токенов','tokens')}</span></div>
          ${c.model?`<button class="pill-btn" data-act="limit">${L('Лимит','Limit')}</button>`:''}
        </div>
        <div class="ctx-bar-wrap">
          <div class="ctx-bar">
            <div class="ctx-seg-base" style="width:${(baseFrac*100).toFixed(1)}%"></div>
            <div class="ctx-seg-chat ${pct>=85?'bad':pct>=60?'warn':''}" style="width:${(chatFrac*100).toFixed(1)}%"></div>
          </div>
          <div class="ctx-note">${c.used!=null?L('По данным последнего запроса','Based on last reported request'):L('В журнале нет актуального замера','No recent usage sample in log')}</div>
        </div>
      </div>
    </div>
    <div class="ctx-grid">
      <div class="ctx-cell" title="${L('Оценка базовых инструкций, навыков и схем инструментов в контексте.','Estimated base instructions, skills catalog, and tool schemas in context.')}">
        <div class="ctx-cell-lbl"><i class="sw" style="background:#2563eb"></i>${L('Инструкции','Instructions')}</div>
        <div class="ctx-cell-val">${base?'≈'+shortTok(base):'—'}</div>
        <div class="ctx-cell-sub">${base?basePct+'% · '+L('база','base'):L('нет оценки','no estimate')}</div>
      </div>
      <div class="ctx-cell" title="${L('Диалог, файлы и результаты вызовов (вход за вычетом базовых инструкций).','Dialogue, files, and tool outputs (input minus base instructions).')}">
        <div class="ctx-cell-lbl"><i class="sw" style="background:${chatStroke}"></i>${L('Диалог и файлы','Chat & files')}</div>
        <div class="ctx-cell-val">${c.used!=null?(base?'≈':'')+shortTok(chatTok):'—'}</div>
        <div class="ctx-cell-sub">${c.used!=null?chatPct+'% · '+L('история','history'):L('нет замера','no data')}</div>
      </div>
      <div class="ctx-cell" title="${L('Остаток до лимита контекстного окна.','Remaining headroom before context limit.')}">
        <div class="ctx-cell-lbl"><i class="sw" style="background:#cbd5e1"></i>${L('Свободно','Free')}</div>
        <div class="ctx-cell-val">${c.pct!=null?(c.guess?'≈':'')+shortTok(freeTok):'—'}</div>
        <div class="ctx-cell-sub">${c.pct!=null?freePct+'% '+L('до лимита','remaining'):L('нет замера','no data')}</div>
      </div>
      <div class="ctx-cell" title="${L('Доля входных токенов из кэша. Они входят в общий объём.','Share of input tokens served from cache (included in total input).')}">
        <div class="ctx-cell-lbl">${ic('database',12)} ${L('Из кэша','Cached')}</div>
        <div class="ctx-cell-val">${cachePct!=null?cachePct+'%':'—'}</div>
        <div class="ctx-cell-sub">${c.cached?shortTok(c.cached)+' '+L('из кэша','cached'):L('нет замера','no data')}</div>
      </div>
    </div>
    <div class="ctx-tags">
      ${c.model?`<span class="meta-pill">${ic(APP_ICON[app],12)}<b>${esc(c.model)}</b></span>`:''}
      ${rep.compactions?`<span class="meta-pill" style="color:var(--amber);border-color:#fde2bf">${ic('archive',12)}${L('Сжатий','Compactions')}: <b>${rep.compactions}</b></span>`:''}
      ${quotaPills(c.quotas)}
    </div>
  </div>`
}

function renderSessionInstructions(){
  const insts=rep.instructions||[]
  if(!insts.length)return `<div class="ctx-note">${L('Журнал не раскрывает начальный набор инструкций. Файлы на диске доступны во вкладке «Подключено».','The log does not expose initial instructions. Files on disk are available in Connected.')}</div>`
  const instTok=insts.filter(x=>!x.historical).reduce((s,x)=>s+(x.tokens||0),0)
  const placed=new Set()
  const take=fn=>insts.filter((x,i)=>{if(placed.has(i)||!fn(x))return false;placed.add(i);return true})
  const buckets=[
    [L('Глобальные инструкции','Global instructions'),take(x=>x.kind==='rule'&&x.ruleScope==='global')],
    [L('Инструкции проекта','Project instructions'),take(x=>x.kind==='rule'&&x.ruleScope==='project')],
    [L('Правила плагинов','Plugin rules'),take(x=>x.kind==='rule'&&x.ruleScope==='plugin')],
    [L('Навыки и MCP','Skills & MCP'),take(x=>['catalog','schema','skill','mcp'].includes(x.kind))],
    [L('Хуки','Hooks'),take(x=>x.kind==='hook')],
    [L('Системный контекст харнесса','Harness system context'),take(()=>true)]
  ].filter(([,arr])=>arr.length)

  return `<div class="inst-card">
    <button class="inst-head" data-toggle-inst="1">
      <span class="row">${ic('book-open-text',16)}<span>${L('Инструкции и контекст этой сессии','Session instructions & context')}</span><span style="font-weight:400;color:var(--sub);font-size:12px">(${insts.length}${instTok?` · ≈${shortTok(instTok)} ${L('ток.','tok.')}`:''})</span></span>
      ${ic(instOpen?'chevron-up':'chevron-down',15)}
    </button>
    ${instOpen?`<div class="inst-body">${buckets.map(([lbl,arr])=>`<div class="inst-subgrp">
      <div class="inst-sublbl">${lbl}</div>
      ${arr.map(x=>{
        const idx=insts.indexOf(x)
        return `<button class="tool-row" data-inst="${idx}">
          ${renderTile(x,'tool-ic',15)}
          <div class="tool-main"><span class="tool-name-row"><span class="tool-name cut">${esc(trText(x.name))}</span>${originBadge(x)}</span><span class="tool-sub cut">${esc(trText(x.sub))}</span></div>
          <div class="row" style="gap:6px;flex:none">
            ${x.fileKey?`<span title="${L('Можно открыть и изменить файл','View or edit file on disk')}" style="color:var(--blue)">${ic('pencil',13)}</span>`:''}
            <span class="tok-pill ${x.tokens>=3000?'hi':!x.tokens?'zero':''}">${x.tokens?`≈${num(x.tokens)} ${L('ток.','tok.')}`:'—'}</span>
          </div>
        </button>`
      }).join('')}
    </div>`).join('')}</div>`:''}
  </div>`
}

let findOpen=false,findText='',hitIndex=0
function findHits(){
  const q=findText.trim().toLowerCase(),hits=[]
  if(!q)return hits
  rep.messages.forEach((m,i)=>{
    if(m.text.toLowerCase().includes(q))hits.push(String(i))
    m.calls.forEach((c,j)=>{
      if([c.name,c.tool,c.sub,c.description,c.filePath,c.detail,...Object.values(c.facts||{})].some(t=>t?.toLowerCase().includes(q)))hits.push(i+':'+j)
    })
  })
  return hits
}
function showHit(id){
  const [i,j]=id.split(':').map(Number)
  const m=rep.messages[i]
  if(!m)return
  tab='chat'
  const key=msgKey(m,i)
  collapsedTools.delete(key);expandedMsgs.add(key);msgFilter[key]='all'
  if(j!=null){
    openCalls.add(id)
    if(findOpen&&findText.trim()&&m.calls[j].detail?.toLowerCase().includes(findText.trim().toLowerCase()))rawCalls.add(id)
  }
  draw(true)
  const el=j==null?$(`[data-msg="${i}"] .user-bubble`):$(`[data-call="${id}"]`)
  el?.scrollIntoView({block:'center'})
  el?.classList.add('focus-hit')
  if(findOpen&&findText.trim()){
    const root=j==null?el?.querySelector('.user-text'):el?.closest('article')
    const q=findText.trim().toLowerCase()
    if(!root)return
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT)
    let node
    while(node=walker.nextNode()){
      if(node.parentElement.closest('svg'))continue
      const at=node.data.toLowerCase().indexOf(q)
      if(at<0||at+q.length>node.length)continue
      const range=document.createRange()
      range.setStart(node,at);range.setEnd(node,at+q.length)
      const mark=document.createElement('mark')
      range.surroundContents(mark)
      mark.scrollIntoView({block:'center'})
      break
    }
  }
}
function findStep(delta){
  const hits=findHits()
  hitIndex=hits.length?(hitIndex+delta+hits.length)%hits.length:0
  if(hits.length)showHit(hits[hitIndex])
  else draw(true)
  if($('#findCount'))$('#findCount').textContent=hits.length?`${hitIndex+1} / ${hits.length}`:'0'
}
const groupInfo={
  skill:['Навыки','Skills','sparkles'],rule:['Инструкции','Rules','book-marked'],mcp:['MCP','MCP','plug'],
  file_read:['Чтение','Reads','scan-text'],file_edit:['Правки','Edits','file-diff'],cmd:['Команды','Commands','terminal'],
  search:['Поиск','Search','text-search'],agent:['Субагенты','Subagents','bot-message-square'],hook:['Хуки','Hooks','webhook'],
  plan:['План','Plan','list-checks'],compact:['Сжатие','Compaction','archive'],other:['Прочее','Other','workflow'],
  errors:['Ошибки','Errors','circle-alert']
}
function groupOf(c){
  if(['system','developer','environment','memory','catalog','schema'].includes(c.kind))return 'rule'
  if(c.kind==='error')return 'errors'
  return groupInfo[c.kind]?c.kind:'other'
}
function eventStatus(c){
  if(!c.ok)return [L('Ошибка','Error'),'failed','circle-alert']
  if(c.event){
    if(c.kind==='skill')return [L('В сообщении','In message'),'recorded','notebook-text']
    return [L('Событие','Event'),'recorded','clock']
  }
  if(c.returnedSkills?.length)return [c.skills?.length>c.returnedSkills.length?L('Часть навыков','Partial skills'):L('Текст получен','Text loaded'),'received','circle-check']
  if(c.received===false)return [L('Без вывода','Empty'),'recorded','circle-dashed']
  if(c.received)return [L('Есть ответ','Output'),'received','arrow-down']
  return [L('Запрос','Request'),'recorded','circle-dashed']
}
function eventSubtitle(c){
  const facts=c.facts||{}
  if(c.event)return trText(c.sub)
  if(c.kind==='skill')return c.tool==='Skill'?L('Навык · вызов','Skill · invoked'):L('Навык · чтение SKILL.md','Skill · SKILL.md read')
  if(c.kind==='mcp')return 'MCP · '+(facts['Запрос']||(isEn()?c.descriptionEn:c.description)||L('Вызов инструмента','Tool call'))
  if(c.kind==='rule')return L('Чтение инструкции','Read instruction file')
  if(c.kind==='cmd')return trText(facts['Отчёт тестов']||facts['Действие']||L('Команда терминала','Terminal command'))
  if(c.kind==='file_read')return trText(facts['Запрошено']||(facts['Пути в запросе']?L('Чтение нескольких файлов','Read multiple files'):L('Чтение файла','Read file')))
  if(c.kind==='file_edit')return facts['В запросе']?L('Патч · ','Patch · ')+trText(facts['В запросе']):L('Запрос на изменение файла','File edit request')
  return trText(c.sub.split(' · ').filter(t=>!['есть вывод по порядку','есть результат','вызов в журнале','пустой результат','ошибка'].includes(t)).join(' · '))
}
function eventDetails(c,id){
  const facts={}
  for(const [k,v] of Object.entries(c.facts||{}))facts[isEn()?(FACT_KEY_EN[k]||k):k]=isEn()?trText(v):v
  const desc=isEn()?(c.descriptionEn||c.description):c.description
  if(desc)facts[L('Назначение','Purpose')]=desc
  if(c.filePath)facts[L('Файл','File')]=c.filePath
  if(c.returnedSkills?.length)facts[L('Текст навыка','Skill text')]=c.returnedSkills.join(', ')
  if(c.event&&!c.facts?.['Событие'])facts[L('Источник','Source')]=trText(c.sub)
  if(c.event&&['skill','rule','hook'].includes(c.kind)&&c.detail&&!c.facts?.['Событие'])facts[L('Фрагмент','Snippet')]=c.detail.slice(0,240)+(c.detail.length>240?'…':'')
  if(c.tool&&c.kind!=='mcp')facts[c.event?L('Тип события','Event type'):L('Инструмент','Tool')]=c.tool
  if(c.kind==='mcp'&&c.tool?.startsWith('exec · '))facts[L('Обвязка','Wrapper')]='exec'
  if(!c.event&&!('received' in c)&&!c.facts?.['Состояние'])facts[L('Результат','Result')]=L('Нет связанного ответа в журнале','No matching output in log')
  if(c.ordered)facts[L('Связь','Matching')]=L('По порядку событий, без ID вызова','Matched by order, no call ID')
  if(c.tokens)facts[L('Оценка','Estimate')]=`≈${num(c.tokens)} ${L('ток.','tok.')} · ${c.estimate==='delta'?L('по приросту контекста','from context growth'):L('по длине записи','from logged length')}`
  if(c.time&&relTime(c.time))facts[L('Время','Time')]=relTime(c.time)
  const raw=rawCalls.has(id)
  const label=c.event?L('Запись журнала','Log entry'):L('Вызов и результат','Call & output')
  const diff=c.diff?`<details class="patch"><summary>${ic('file-diff',14)} ${L('Предложенные изменения','Proposed changes')}</summary><pre>${c.diff.split('\n').map(l=>`<span class="${l.startsWith('+')?'added':l.startsWith('-')?'removed':''}">${esc(l)}</span>`).join('\n')}</pre></details>`:''
  return `<div class="evidence" id="detail-${id}">
    <dl>${Object.entries(facts).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
    ${diff}
    <div class="evidence-actions">
      <button data-raw="${id}" aria-expanded="${raw}">${ic('braces',14)} ${label} ${ic(raw?'chevron-up':'chevron-down',13)}</button>
      ${c.fileKey?`<button data-open-file="${id}">${ic('file-search',14)} ${L('Файл на диске','File on disk')} ${ic('arrow-up-right',13)}</button>`:''}
    </div>
    ${raw?`<pre class="journal">${esc(c.detail||L('Нет текста в журнале','No log text'))}</pre>`:''}
  </div>`
}
const GROUP_ORDER=['errors','skill','rule','hook','mcp','file_read','file_edit','cmd','search','plan','agent','compact','other']
function eventCard(c,id){
  const open=openCalls.has(id)
  const [status,tone,icon]=eventStatus(c)
  const tokHtml=c.tokens?`<span class="tok-pill ${c.tokens>=3000?'hi':''}" title="${esc(c.estimate==='delta'?L('Оценка по приросту контекста','Estimated from context growth'):L('Оценка по длине записи','Estimated from logged length'))}">≈${shortTok(c.tokens)}</span>`:''
  return `<article class="event-card ${open?'expanded':''} ${tone}" data-event="${esc(c.kind)}">
    <button class="tool-row" data-call="${id}" aria-expanded="${open}" title="${esc(isEn()?eventSubtitle(c):(c.hint||c.sub))}">
      ${renderTile(c,'tool-ic',17)}
      <span class="tool-main">
        <span class="tool-name-row"><span class="tool-name cut">${esc(trText(c.name))}</span>${originBadge(c)}</span>
        <span class="tool-sub cut">${esc(eventSubtitle(c))}</span>
      </span>
      <span class="event-right">${tokHtml}<span class="event-state">${ic(icon,13)}<span>${status}</span></span>${ic(open?'chevron-up':'chevron-down',14)}</span>
    </button>
    ${open?eventDetails(c,id):''}
  </article>`
}
function plural(n,one,few,many,enOne,enMany){
  if(isEn())return n+' '+(n===1?enOne:enMany)
  return n+' '+(n%100>=11&&n%100<=14?many:n%10===1?one:n%10>=2&&n%10<=4?few:many)
}
function messageSummary(calls,mi,mk,folded,tokens,shown){
  const filtered=shown.length!==calls.length
  if(filtered)tokens=shown.reduce((sum,[c])=>sum+(c.event?0:c.tokens||0),0)
  const total=calls.filter(c=>!c.event).length
  const events=calls.length-total
  const label=[total&&plural(total,'вызов','вызова','вызовов','call','calls'),events&&plural(events,'событие','события','событий','event','events')].filter(Boolean).join(L(' и ',' and '))
  const counts={}
  for(const c of calls){
    const group=groupOf(c)
    if(group!=='errors')counts[group]=(counts[group]||0)+1
    if(!c.ok||group==='errors')counts.errors=(counts.errors||0)+1
  }
  const active=msgFilter[mk]||'all'
  const groups=Object.keys(counts).sort((a,b)=>GROUP_ORDER.indexOf(a)-GROUP_ORDER.indexOf(b))
  const chipsHtml=groups.length>1?`<div class="chips msg-chips">
    <button class="chip ${active==='all'?'active':''}" data-mfilter="${mi}:all">${L('Все','All')} (${calls.length})</button>
    ${groups.map(group=>{
      const [ruLbl,enLbl,icon]=groupInfo[group]
      const lbl=isEn()?enLbl:ruLbl
      return `<button class="chip ${active===group?'active':''} ${group==='errors'?'problem':''}" data-mfilter="${mi}:${group}" title="${L('Фильтр','Filter')} · ${lbl}">${ic(icon,12)}${lbl} (${counts[group]})</button>`
    }).join('')}
  </div>`:''
  return `<div class="summary-head">
    <button class="tools-toggle" data-fold-msg="${mi}" aria-expanded="${!folded}">
      ${ic(folded?'chevron-right':'chevron-down',14)} ${filtered?L(`Показано ${shown.length} из ${calls.length}`,`Showing ${shown.length} of ${calls.length}`):label}
      ${tokens?`<span title="${L('Сумма оценок показанных вызовов, без служебных событий','Sum of shown call estimates, excluding system events')}">≈${num(tokens)} ${L('ток.','tok.')}</span>`:''}
    </button>
    ${folded?'':chipsHtml}
  </div>`
}

function renderChat(){
  const msgs=rep.messages||[]
  const allFolded=msgs.length>0&&msgs.every((m,i)=>collapsedTools.has(msgKey(m,i)))
  const feedHtml=msgs.length?`
    <div class="feed-bar">
      <span class="feed-title">${ic('layers',16)} ${L('Ход работы','Timeline')}</span>
      <button class="btn-soft" data-fold-all="${allFolded?'0':'1'}">${ic(allFolded?'chevrons-up-down':'chevrons-down-up',13)} ${allFolded?L('Развернуть все','Expand all'):L('Свернуть все','Collapse all')}</button>
    </div>
    <div class="chat-feed">${msgs.map((m,mi)=>{
      const mk=msgKey(m,mi)
      const mText=String(m.text??'')
      const mCalls=m.calls||[]
      const long=mText.length>260||mText.split('\n').length>4
      const exp=expandedMsgs.has(mk)
      const folded=collapsedTools.has(mk)
      const mf=msgFilter[mk]||'all'
      const calls=mCalls.map((c,ci)=>[c,ci]).filter(([c])=>mf==='all'||groupOf(c)===mf||(mf==='errors'&&!c.ok))

      return `<div class="msg-group" data-msg="${mi}">
        ${mText?`<div class="user-bubble">
          <div class="user-meta">
            <span class="row" style="gap:5px;font-weight:600;color:var(--ink)">${ic('user',13)} ${L('Вы','You')}</span>
            <span>${relTime(m.time)}${m.ctxAfter?` · ${L('контекст','context')} ${shortTok(m.ctxAfter)}`:''}</span>
          </div>
          <div class="user-text ${long&&!exp?'clamped':''}">${esc(mText)}</div>
          ${long?`<button class="expand-txt" data-exp-msg="${mi}">${exp?L('Свернуть текст','Show less'):L('Показать полностью','Show full message')}</button>`:''}
        </div>`:''}
        ${!mText?`<div class="ctx-note">${L('До первого сообщения','Before first message')}</div>`:''}
        <div class="tools-wrap">
          ${mCalls.length?messageSummary(mCalls,mi,mk,folded,m.toolsTokens,calls):`<span class="ctx-note">${L('Вызовов в журнале пока нет','No tool calls recorded yet')}</span>`}
          ${folded?'':calls.map(([c,ci])=>eventCard(c,mi+':'+ci)).join('')}
        </div>
      </div>`
    }).join('')}</div>`
  :`<div class="empty">${L('В этой сессии пока нет сообщений пользователя. Выберите другой чат на вкладке «Чаты».','No user messages in this session yet. Pick another conversation in Chats.')}</div>`

  const search=findOpen?`<div class="feed-find"><input id="feedFind" aria-label="${L('Поиск по ленте','Search timeline')}" placeholder="${L('Сообщение, команда, путь или результат','Message, command, path, or output')}" value="${esc(findText)}"><span id="findCount"></span><button data-step="-1" title="${L('Назад','Previous')}">${ic('arrow-up',14)}</button><button data-step="1" title="${L('Далее','Next')}">${ic('arrow-down',14)}</button><button data-endfind="1" title="${L('Закрыть','Close')}">${ic('x',14)}</button></div>`:''
  return search+renderSessionBanner()+renderContextHero()+renderSessionInstructions()+feedHtml
}

function connectedData(){
  const rGlobal=rep.inv.rules.filter(r=>(r.ruleScope||'global')==='global')
  const rProject=rep.inv.rules.filter(r=>r.ruleScope==='project')
  const rPlugin=rep.inv.rules.filter(r=>r.ruleScope==='plugin')
  const rOther=rep.inv.rules.filter(r=>!['global','project','plugin'].includes(r.ruleScope||'global'))
  return [
    ['plugins',L('Плагины','Plugins'),L('Готовые пакеты расширений: один плагин может сразу добавлять навыки, правила, хуки и MCP-серверы.','Extension packages bundling skills, rules, hooks, and MCP servers.'),rep.inv.plugins,'plugins'],
    ['skills',L('Навыки (SKILL.md)','Skills (SKILL.md)'),L('Отдельные сценарии в файлах SKILL.md под конкретные задачи — бывают встроенными, глобальными, из проекта или внутри плагина.','Task-specific SKILL.md playbooks — built-in, global, project-level, or bundled in a plugin.'),rep.inv.skills,'skills'],
    ['mcp',L('MCP-серверы','MCP Servers'),L('Внешние и встроенные серверы, которые дают модели инструменты (API, документацию, базы, браузер).','External and built-in servers exposing tools to the model (APIs, docs, databases, browser).'),rep.inv.mcp,'mcp'],
    ['rules_global',L('Глобальные инструкции','Global instructions'),L('Ваши общие файлы правил (AGENTS.md, GEMINI.md, CLAUDE.md) — действуют во всех проектах.','Shared rules files (AGENTS.md, GEMINI.md, CLAUDE.md) applied across projects.'),rGlobal,'rules'],
    ['rules_project',L('Инструкции проекта','Project instructions'),L('Файлы правил внутри папки открытого проекта — действуют только в этом проекте.','Rules files found inside the active project directory.'),rProject,'rules'],
    ['rules_plugin',L('Правила плагинов','Plugin rules'),L('Дополнительные правила поведения, подключённые вместе с плагинами.','Additional behavior rules shipped inside installed plugins.'),[...rPlugin,...rOther],'rules'],
    ['hooks',L('Хуки','Hooks'),L('Скрипты-перехватчики, которые срабатывают автоматически на событиях агента.','Event handlers triggered automatically during the agent lifecycle.'),rep.inv.hooks,'hooks']
  ]
}

function renderConnectedResults(){
  const cats=connectedData()
  const q=invQuery.trim().toLowerCase()
  const sections=cats.filter(([id])=>invCat==='all'||invCat===id).map(([id,title,subtitle,arr,origKey])=>{
    const items=arr.filter(x=>!q||[x.name,x.desc,x.descEn,x.scope,trText(x.scope),x.originLabel,x.origin,x.path,x.plugin,...(x.tools||[])].join(' ').toLowerCase().includes(q))
    if(!items.length)return ''
    return `<div class="cat-sec">
      <div class="cat-head"><h3>${title}</h3><p>${subtitle}</p></div>
      <div class="cat-grid">${items.map(x=>{
        const idx=rep.inv[origKey].indexOf(x)
        const canToggle=app==='Codex'&&((x.kind==='plugin'&&x.tomlKey)||(x.kind==='mcp'&&x.config))
        const on=x.state!=='off'
        const meta=[]
        const sc=trText(String(x.scope||'').trim())
        const ol=isEn()?(x.origin==='project'?'Project':x.origin==='builtin'?'Built-in':'Global'):String(x.originLabel||'').trim()
        if(sc&&sc.toLowerCase()!==ol.toLowerCase())meta.push(esc(sc))
        if(x.tokens)meta.push(`≈${shortTok(x.tokens)} ${L('ток.','tok.')}`)
        if(x.listed)meta.push(L('в каталоге сессии','in session catalog'))
        if(x.returned)meta.push(L('текст в результате','text returned'))
        if(x.inPrompt)meta.push(L('инструкция в журнале','in prompt log'))
        if(x.state==='partial')meta.push(L('частично по лимиту','truncated by limit'))
        if(x.state==='limit')meta.push(L('за лимитом','over limit'))
        if(x.state==='broken')meta.push(L('файл недоступен','file missing'))
        if(x.state==='manual')meta.push(L('вручную','manual'))
        if(x.kind==='skill'&&!x.listed&&!x.inPrompt&&x.state==='on')meta.push(L('на диске','on disk'))
        if(x.jump)meta.push(`<button class="jump" data-jump="${esc(x.jump)}">${L('К событию','Jump to call')}</button>`)
        if(x.here>0)meta.push(`<span class="used-dot">${L('вызовов','calls')}: ${x.here}</span>`)
        else if(x.recent>0)meta.push(L(`за ${rep.scanned} чат.: ${x.recent}`,`last ${rep.scanned} chats: ${x.recent}`))
        if(!on)meta.push(`<span class="off-tag">${L('выключен','disabled')}</span>`)
        return `<div class="cat-item" role="button" tabindex="0" data-inv="${origKey}:${idx}">
          ${renderTile(x,'cat-logo',20)}
          <div class="cat-body">
            <div class="cat-name"><span class="cut">${esc(x.name)}</span>${originBadge(x)}</div>
            <div class="cat-desc">${esc(isEn()?(x.descEn||x.desc):x.desc)}</div>
            <div class="cat-meta">${meta.join(' · ')}</div>
          </div>
          <div class="cat-act">
            ${canToggle?`<button class="switch-btn ${on?'':'off'}" data-tog-kind="${esc(x.kind)}" data-tog-target="${esc(x.tomlKey||x.name)}" data-tog-next="${on?'0':'1'}">${on?L('Вкл','On'):L('Выкл','Off')}</button>`:
              `<span style="color:var(--muted)">${ic(x.key?'chevron-right':'folder-open',16)}</span>`}
          </div>
        </div>`
      }).join('')}</div>
    </div>`
  }).filter(Boolean).join('')
  return sections||`<div class="empty">${L('Ничего не найдено','Nothing found')}</div>`
}

function renderConnected(){
  const cats=connectedData()
  const filterBtns=[['all',L('Все','All')],...cats.filter(c=>c[3].length>0).map(([id,t,,arr])=>[id,`${t} (${arr.length})`])]
  if(invCat!=='all'&&!filterBtns.some(([id])=>id===invCat))invCat='all'
  return `<div class="conn-top">
      <h2 class="conn-title">${L('Подключено','Connected')}</h2>
      <span class="live-pill"><i class="dot live"></i>${L('Автообновление','Live')}</span>
    </div>
    <label class="search-pill">${ic('search',16)}<input id="invSearch" type="search" placeholder="${L('Поиск плагинов, навыков, MCP, инструкций, хуков… (Ctrl+K)','Search plugins, skills, MCP, rules, hooks… (Ctrl+K)')}" value="${esc(invQuery)}"></label>
    <div class="chips">${filterBtns.map(([id,l])=>`<button class="chip ${invCat===id?'active':''}" data-icat="${id}">${l}</button>`).join('')}</div>
    <div id="invResults">${renderConnectedResults()}</div>`
}

function renderSessionResults(){
  const q=sessQuery.trim().toLowerCase()
  const list=sessions.filter(s=>s.app===app&&(!q||String(s.title||'').toLowerCase().includes(q)||String(s.cwd||'').toLowerCase().includes(q)))
  return list.map(s=>`<button class="sess-row ${s.id===rep?.id?'cur':''}" data-pick-sess="${esc(s.id)}">
    <span class="tool-ic t-file_read">${ic('message-square',15)}</span>
    <div class="tool-main">
      <span class="tool-name cut">${esc(trText(s.title)||L('Без названия','Untitled'))}</span>
      <span class="tool-sub cut">${s.cwd?esc(s.cwd):L('Глобальная сессия','Global session')}</span>
    </div>
    <div class="row" style="gap:6px;flex:none">
      <span style="font-size:11.5px;color:var(--muted);white-space:nowrap">${relTime(s.time)}</span>
      ${s.id===rep?.id?`<span style="color:var(--blue)">${ic('check',15)}</span>`:''}
    </div>
  </button>`).join('')||`<div class="empty">${L('Сессий для этого приложения не найдено','No sessions found for this app')}</div>`
}

function renderSessions(){
  const total=sessions.filter(s=>s.app===app).length
  return `<div class="conn-top"><h2 class="conn-title">${L('Чаты','Chats')} · ${esc(app)}</h2><span style="font-size:12.5px;color:var(--sub)">${plural(total,'сессия','сессии','сессий','session','sessions')}</span></div>
    <label class="search-pill">${ic('search',16)}<input id="sessSearch" type="search" placeholder="${L('Поиск по названию чата или проекту…','Search by chat title or project…')}" value="${esc(sessQuery)}"></label>
    <div class="sess-list" id="sessResults">${renderSessionResults()}</div>`
}

function renderOverlay(){
  const o=overlay
  if(o.type==='file'){
    const f=editState
    const hasCall=Boolean(o.callDetail)
    const mode=o.mode||'file'
    return `<div class="drawer">
      <div class="drawer-bar">
        <button class="btn-soft" data-close-ov="1">${ic('arrow-left',14)} ${L('Назад','Back')}</button>
        <b class="grow cut" style="font-size:14.5px">${esc(trText(f.title))}</b>
        ${f.path?`<button class="btn-soft" data-reveal="${esc(f.path)}">${ic('folder-open',13)} ${L('Папка','Folder')}</button>`:''}
        ${f.path?`<button class="icon-btn" data-copy="${esc(f.path)}" title="${L('Копировать путь','Copy path')}">${ic('copy',14)}</button>`:''}
      </div>
      ${hasCall?`<div class="seg" style="align-self:flex-start">
        <button class="seg-btn ${mode==='file'?'active':''}" data-ov-mode="file">${L('Файл на диске','File on disk')}</button>
        <button class="seg-btn ${mode==='call'?'active':''}" data-ov-mode="call">${L('Запись журнала','Log entry')} (≈${num(o.tokens)} ${L('ток.','tok.')})</button>
      </div>`:''}
      ${mode==='call'?`<pre class="codebox">${esc(o.callDetail)}</pre>`:`
        <div class="drawer-path">${esc(f.path)}</div>
        <textarea id="fileArea" class="codebox" spellcheck="false" ${f.editing?'':'readonly'}></textarea>
        <div class="row" style="justify-content:space-between;flex-wrap:wrap">
          <span style="font-size:12px;color:var(--sub)">${f.editable?(f.editing?L('Правка · перед записью покажем diff и создадим бэкап','Editing · diff preview and backup before saving'):L('Файл доступен для редактирования','Editable file')):L('Только чтение (управляется самим приложением)','Read-only (managed by the host app)')}</span>
          ${f.editable?`<div class="row" style="gap:6px">${f.editing?`<button id="cancelEditBtn" class="btn-soft">${L('Отмена','Cancel')}</button>`:''}<button id="editBtn" class="btn-primary">${f.editing?L('Проверить и сохранить','Review & save'):L('Изменить файл','Edit file')}</button></div>`:''}
        </div>
      `}
    </div>`
  }
  return `<div class="drawer">
    <div class="drawer-bar">
      <button class="btn-soft" data-close-ov="1">${ic('arrow-left',14)} ${L('Назад','Back')}</button>
      <b class="grow cut" style="font-size:14.5px">${esc(trText(o.title))}</b>
      ${o.path?`<button class="btn-soft" data-reveal="${esc(o.path)}">${ic('folder-open',13)} ${L('Папка','Folder')}</button>`:''}
      <button class="btn-soft" data-copy-ov="1">${ic('copy',13)} ${L('Копировать','Copy')}</button>
    </div>
    ${o.sub?`<div style="font-size:12px;color:var(--sub)">${esc(trText(o.sub))}</div>`:''}
    <pre class="codebox">${esc(o.text)}</pre>
  </div>`
}

function draw(preserveScroll=false){
  renderHeader()
  const box=$('#main')
  if(!rep){
    box.innerHTML=loadErr?`<div class="empty"><p style="margin-bottom:10px">${esc(loadErr)}</p><button class="btn-primary" data-retry="1">${L('Повторить','Retry')}</button></div>`:`<div class="empty">${L('Загрузка…','Loading…')}</div>`
    return
  }
  const prevTop=preserveScroll?box.scrollTop:0
  const ae=preserveScroll?document.activeElement:null
  const activeId=ae?.id||null
  const selStart=ae&&'selectionStart' in ae?ae.selectionStart:null
  const selEnd=ae&&'selectionEnd' in ae?ae.selectionEnd:null
  const selDir=ae&&'selectionDirection' in ae?ae.selectionDirection:undefined

  if(overlay){
    box.innerHTML=renderOverlay()
    if(overlay.type==='file'&&(overlay.mode||'file')==='file'){
      const ta=$('#fileArea');ta.value=editState.current
      ta.oninput=()=>{editState.current=ta.value;dirty=ta.value!==editState.original;host(dirty?'dirty':'clean');if($('#editBtn'))$('#editBtn').disabled=editState.editing&&!dirty}
      if(editState.editing){ta.focus();if($('#editBtn'))$('#editBtn').disabled=!dirty}
      if($('#editBtn'))$('#editBtn').onclick=saveEditedFile
      if($('#cancelEditBtn'))$('#cancelEditBtn').onclick=()=>{editState.current=editState.original;editState.editing=false;dirty=false;host('clean');draw()}
    }
    return
  }

  box.innerHTML=tab==='chat'?renderChat():tab==='connected'?renderConnected():renderSessions()
  const field=$('#feedFind')
  if(field)field.oninput=()=>{findText=field.value;hitIndex=0;findStep(0)}
  const is=$('#invSearch')
  if(is)is.oninput=()=>{invQuery=is.value;const r=$('#invResults');if(r)r.innerHTML=renderConnectedResults()}
  const ss=$('#sessSearch')
  if(ss)ss.oninput=()=>{sessQuery=ss.value;const r=$('#sessResults');if(r)r.innerHTML=renderSessionResults()}
  if(preserveScroll){
    box.scrollTop=prevTop
    if(activeId&&$('#'+activeId)){
      const el=$('#'+activeId);el.focus()
      if(selStart!=null)try{el.setSelectionRange(selStart,selEnd??selStart,selDir)}catch{}
    }
  }
}

async function openFileOverlay(key,title,extra={}){
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  let data
  try{data=await api('read',{key})}
  catch(error){
    if(n!==serial)return
    if(!extra.callDetail)throw error
    overlay={type:'text',title,sub:L('Доступна только запись журнала','Only log entry is available'),text:extra.callDetail}
    draw();return
  }
  if(n!==serial)return
  const normText=data.text.replace(/\r\n/g,'\n')
  editState={key,title,path:data.path,version:data.version,editable:data.editable,original:normText,current:normText,editing:false}
  overlay={type:'file',mode:'file',...extra}
  draw()
}

async function saveEditedFile(){
  const f=editState
  if(!f)return
  if(!f.editing){f.editing=true;draw();return}
  const a=f.original.split('\n'),z=f.current.split('\n')
  let i=0;while(i<a.length&&i<z.length&&a[i]===z[i])i++
  while(a.length>i&&z.length>i&&a.at(-1)===z.at(-1)){a.pop();z.pop()}
  const diff=[...a.slice(i).map(x=>'− '+x),...z.slice(i).map(x=>'+ '+x)].join('\n')
  const ok=await askDialog({title:L('Сохранить изменения на диск?','Save changes to disk?'),note:L(`${f.path} (строка ${i+1}). Будет создана резервная копия.`,`${f.path} (line ${i+1}). A backup will be created.`),diff,okText:L('Сохранить','Save')})
  if(!ok)return
  const btn=$('#editBtn');if(btn)btn.disabled=true
  const n=++serial;deferredSnap=null
  try{
    const res=await api('save',{key:f.key,version:f.version,text:f.current})
    if(n!==serial)return
    f.version=res.version;f.original=f.current;f.editing=false;dirty=false;host('clean')
    toast(L('Файл сохранён (резервная копия создана)','File saved (backup created)'))
    try{
      const fresh=await api('inspect',{id:rep.id,app})
      if(n===serial)rep=fresh
    }catch{}
  }finally{
    if(btn)btn.disabled=false
    if(n===serial)draw()
  }
}

async function askLimit(){
  const model=rep?.ctx?.model
  if(!model)return
  const val=await askDialog({title:L(`Лимит контекста для ${model}`,`Context limit for ${model}`),note:L('Укажите размер контекстного окна в токенах (от 4 000 до 10 000 000):','Enter context window size in tokens (4,000 to 10,000,000):'),inputVal:rep.ctx.limit||200000,okText:L('Применить','Apply')})
  if(val===false)return
  const lim=Number(val)
  if(!Number.isFinite(lim)||lim<4000||lim>10_000_000){toast(L('Введите число от 4 000 до 10 000 000','Enter a number between 4,000 and 10,000,000'));return}
  const n=++serial;deferredSnap=null
  const data=await api('set_limit',{id:rep.id,app,model,limit:Math.round(lim)})
  if(n!==serial)return
  rep=data;toast(L('Лимит обновлён','Limit updated'));draw()
}

$('#main').addEventListener('keydown',e=>{
  if(e.key==='Enter'||e.key===' '){
    const item=e.target.closest('.cat-item[data-inv]')
    if(item){e.preventDefault();item.click()}
  }
})

$('#main').addEventListener('click',async e=>{
  const t=e.target
  if(t.closest('[data-endfind]')){findOpen=false;draw(true);return}
  if(t.closest('[data-step]')){findStep(+t.closest('[data-step]').dataset.step);return}
  const jump=t.closest('[data-jump]')
  if(jump){showHit(jump.dataset.jump);return}
  if(t.closest('[data-retry]')){refresh(true);return}
  if(t.closest('[data-jump-sess]')){tab='sessions';draw();return}
  if(t.closest('[data-act="limit"]')){await askLimit();return}
  if(t.closest('[data-toggle-inst]')){instOpen=!instOpen;draw(true);return}

  const faBtn=t.closest('[data-fold-all]')
  if(faBtn){
    if(faBtn.dataset.foldAll==='1')(rep.messages||[]).forEach((m,i)=>collapsedTools.add(msgKey(m,i)))
    else collapsedTools.clear()
    draw(true);return
  }

  const fmBtn=t.closest('[data-fold-msg]')
  if(fmBtn){
    const i=+fmBtn.dataset.foldMsg,m=rep.messages?.[i]
    if(!m)return
    const mk=msgKey(m,i)
    collapsedTools.has(mk)?collapsedTools.delete(mk):collapsedTools.add(mk)
    draw(true);return
  }

  const instBtn=t.closest('[data-inst]')
  if(instBtn){
    const x=rep.instructions?.[+instBtn.dataset.inst]
    if(!x)return
    if(x.fileKey)await openFileOverlay(x.fileKey,x.name,{mode:'call',callDetail:x.text,tokens:x.tokens})
    else{overlay={type:'text',title:x.name,sub:`${trText(x.sub)} · ≈${num(x.tokens)} ${L('токенов','tokens')}`,text:x.text||L('Нет содержимого','No content'),path:x.filePath};draw()}
    return
  }

  const expBtn=t.closest('[data-exp-msg]')
  if(expBtn){
    const i=+expBtn.dataset.expMsg,m=rep.messages?.[i]
    if(!m)return
    const mk=msgKey(m,i)
    expandedMsgs.has(mk)?expandedMsgs.delete(mk):expandedMsgs.add(mk)
    draw(true);return
  }

  const mfBtn=t.closest('[data-mfilter]')
  if(mfBtn){
    const sep=mfBtn.dataset.mfilter.indexOf(':')
    const mi=+mfBtn.dataset.mfilter.slice(0,sep),val=mfBtn.dataset.mfilter.slice(sep+1)
    const m=rep.messages?.[mi]
    if(!m)return
    const mk=msgKey(m,mi)
    msgFilter[mk]=msgFilter[mk]===val?'all':val
    collapsedTools.delete(mk)
    draw(true);return
  }

  const callBtn=t.closest('[data-call],[data-raw],[data-open-file]')
  if(callBtn){
    const id=callBtn.dataset.call||callBtn.dataset.raw||callBtn.dataset.openFile
    const [mi,ci]=id.split(':').map(Number)
    const c=rep.messages?.[mi]?.calls?.[ci]
    if(!c)return
    if(callBtn.dataset.openFile){await openFileOverlay(c.fileKey,c.name,{callDetail:c.detail,tokens:c.tokens});return}
    const set=callBtn.dataset.raw?rawCalls:openCalls
    if(set.has(id)){set.delete(id);if(set===openCalls)rawCalls.delete(id)}else set.add(id)
    const el=callBtn.closest('.event-card')
    const keyboard=e.detail===0
    el.outerHTML=eventCard(c,id)
    if(keyboard)$(`[data-${set===rawCalls?'raw':'call'}="${id}"]`)?.focus({preventScroll:true})
    return
  }

  const togBtn=t.closest('[data-tog-kind]')
  if(togBtn){
    e.stopPropagation();togBtn.disabled=true
    const n=++serial;deferredSnap=null
    try{
      const data=await api('toggle',{id:rep.id,kind:togBtn.dataset.togKind,target:togBtn.dataset.togTarget,enabled:togBtn.dataset.togNext==='1'})
      if(n!==serial)return
      rep=data;toast(L('Сохранено в config.toml (вступит в силу в новом чате)','Saved to config.toml (applies in new chats)'));draw(true)
    }finally{togBtn.disabled=false}
    return
  }

  const invBtn=t.closest('[data-inv]')
  if(invBtn){
    const [cat,idx]=invBtn.dataset.inv.split(':')
    const x=rep.inv[cat]?.[+idx]
    if(!x)return
    if(x.key)await openFileOverlay(x.key,x.name)
    else{
      const desc=isEn()?(x.descEn||x.desc):x.desc
      const info=[desc,x.scope?L('Источник: ','Source: ')+trText(x.scope):'',x.tools?.length?L('Инструменты:\n• ','Tools:\n• ')+x.tools.join('\n• '):'',x.path?L('Путь: ','Path: ')+x.path:''].filter(Boolean).join('\n\n')
      overlay={type:'text',title:x.name,sub:x.scope,text:info,path:x.path};draw()
    }
    return
  }

  const icatBtn=t.closest('[data-icat]')
  if(icatBtn){invCat=icatBtn.dataset.icat;draw(true);return}

  const pickBtn=t.closest('[data-pick-sess]')
  if(pickBtn){await inspectSession(pickBtn.dataset.pickSess);return}

  const modeBtn=t.closest('[data-ov-mode]')
  if(modeBtn&&overlay){if(dirty){toast(L('Сохраните или отмените правки','Save or discard changes first'));return}overlay.mode=modeBtn.dataset.ovMode;draw();return}

  const revBtn=t.closest('[data-reveal]')
  if(revBtn){await api('reveal',{path:revBtn.dataset.reveal});return}

  const cpBtn=t.closest('[data-copy]')
  if(cpBtn){host('copy:'+cpBtn.dataset.copy);toast(L('Скопировано','Copied'));return}

  if(t.closest('[data-copy-ov]')){host('copy:'+(overlay?.text||''));toast(L('Скопировано','Copied'));return}
  if(t.closest('[data-close-ov]')){if(!await guardDirty())return;overlay=null;editState=null;draw();return}
})

document.addEventListener('keydown',async e=>{
  if($('#dlg').open)return
  if(e.ctrlKey&&e.code==='KeyF'&&!overlay){
    e.preventDefault()
    if(tab==='chat'){findOpen=true;draw(true);$('#feedFind')?.select()}
    else ($('#invSearch')||$('#sessSearch'))?.focus()
    return
  }
  if(e.key==='Enter'&&e.target.id==='feedFind'){e.preventDefault();findStep(e.shiftKey?-1:1);return}
  if(e.key==='Escape'&&!overlay&&findOpen){findOpen=false;draw(true);return}
  if(e.key==='Escape'&&overlay){e.preventDefault();if(await guardDirty()){overlay=null;editState=null;draw()}}
  else if(e.key==='F5'||(e.ctrlKey&&e.code==='KeyR')){e.preventDefault();refresh(true)}
  else if(e.ctrlKey&&e.code==='KeyK'){
    e.preventDefault()
    if(overlay)return
    if(tab==='chat'){tab='connected';draw()}
    ($('#invSearch')||$('#sessSearch'))?.focus()
  }
})

async function switchApp(nextApp){
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  const data=await api('inspect',{app:nextApp})
  if(n!==serial)return
  app=data.app||nextApp;rep=data;overlay=null;editState=null;invCat='all';clearMsgState();draw()
}

async function inspectSession(id){
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  const data=await api('inspect',{id,app})
  if(n!==serial)return
  rep=data;app=rep.app;tab='chat';overlay=null;editState=null;clearMsgState();draw()
}

async function refresh(manual=false){
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  try{
    warmed=''
    const lst=await api('list')
    if(n!==serial)return
    if(lst.icons&&!Object.keys(ICONS).length){ICONS=lst.icons;setupChromeIcons()}
    if(lst.lang==='ru'||lst.lang==='en')lang=lst.lang
    applyChromeLang()
    sessions=lst.sessions;running=lst.running;loadErr=''
    if(lst.error&&manual)toast(lst.error)
    let nextApp=app
    if(!rep){
      const live=['Antigravity','Codex','Claude Code'].find(a=>running[a])
      nextApp=live||(sessions[0]?.app)||'Codex'
    }
    const keepId=rep?.id&&sessions.some(s=>s.id===rep.id)?rep.id:''
    const data=await api('inspect',keepId?{id:keepId,app:nextApp}:{app:nextApp})
    if(n!==serial)return
    overlay=null;editState=null;rep=data;app=rep.app;draw()
    if(manual)toast(L('Обновлено','Refreshed'))
  }catch(e){
    if(n!==serial)return
    loadErr=L('Не удалось загрузить данные: ','Failed to load data: ')+(e?.message||String(e))
    draw();toast(loadErr)
  }
}

const sessSig=arr=>arr.map(s=>`${s.id}:${s.time}:${s.title}`).join('|')
let hostHidden=false,warmed=''
async function warm(){
  if(!rep||hostHidden||document.hidden||overlay||dirty||pointerDown||Object.keys(pending).length)return
  const key=app+':'+rep.id
  if(warmed===key)return
  const data=await api('warm',{app})
  if(!data.more)warmed=key
}
setInterval(warm,1200)
setInterval(async()=>{
  if(hostHidden||document.hidden||(tab==='chat'&&findOpen)||pointerDown||dirty||overlay||$('#dlg').open||Object.keys(pending).length||!rep)return
  const cur=serial,curApp=app
  const x=await api('poll',{id:rep.id,app:curApp,overview:true,full:tab==='sessions',hash:rep.hash||''})
  if(cur!==serial||curApp!==app||dirty||overlay||(tab==='chat'&&findOpen))return
  const sessChanged=sessSig(sessions)!==sessSig(x.sessions)
  sessions=x.sessions;running=x.running
  if(sessChanged)warmed=''
  if(x.snapshot){
    if(pointerDown){deferredSnap={snap:x.snapshot,serial:cur,app:curApp};return}
    if(x.snapshot.id!==rep.id)clearMsgState()
    rep=x.snapshot;draw(true)
  }else if(sessChanged&&tab==='sessions'&&!pointerDown){
    const r=$('#sessResults');if(r)r.innerHTML=renderSessionResults()
    renderHeader()
  }else{
    renderHeader()
  }
},6000)

refresh()
