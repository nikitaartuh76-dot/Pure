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
const embedded=window.pureEmbedded===true
let embeddedThread=embedded&&typeof window.pureThreadId==='string'?window.pureThreadId:''
document.body.classList.toggle('embedded',embedded)
const host=x=>{if(!embedded)chrome.webview.postMessage(x)}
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
  'Каталог скиллов':'Skills catalog','Каталог отложенных инструментов':'Deferred tools catalog',
  'Разрешения и песочница':'Permissions and sandbox','Окружение (папка, оболочка, дата)':'Environment (directory, shell, date)',
  'Роль в команде агентов':'Agent team role','Режим субагентов':'Subagent mode','Режим работы':'Collaboration mode',
  'Память Codex (memories)':'Codex memory','Инструкции пользователя':'User instructions','AGENTS.md (ваши инструкции)':'AGENTS.md (your instructions)',
  'Внешний':'External','Источник неизвестен':'Unknown source',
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
    .replace(/^Проект \(корень\) · /,'Project (root) · ')
    .replace(/^Часть проекта · /,'Project subfolder · ')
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
    .replace(/ · Проект \(корень\) · /g,' · Project (root) · ')
    .replace(/ · Часть проекта · /g,' · Project subfolder · ')
    .replace(/ · Проект · /g,' · Project · ')
    .replace(/ · Общий ~\/\.agents/g,' · Shared ~/.agents')
    .replace(/ · Встроен в Antigravity/g,' · Built into Antigravity')
    .replace(/ · Встроен в Codex/g,' · Built into Codex')
    .replace(/ · Системный Codex/g,' · System Codex')
    .replace(/ · Глобальное \(ваше\)/g,' · Global (yours)')
    .replace(/ · Ваш конфиг/g,' · Your config')
}
function renderDock(){
  const b=$('#dock'),waiting=lastDockRaw==='Жду агента'
  b.textContent=!followApp?L('Привязать','Auto-dock'):waiting?L('Жду агента','Waiting'):L('Отвязать','Undock')
  b.title=!followApp?L('Следовать за окном агента. Если сбоку нет места, появится мини-индикатор.','Follow the agent window. When space is tight, show a mini bar.'):
    waiting?L('Перейдите в Codex, Antigravity или Claude Code. Нажмите ещё раз для отмены.','Focus Codex, Antigravity or Claude Code. Click again to cancel.'):
    L('Рядом с ','Following ')+lastDockRaw+L('. Вернуть свободное окно.','. Restore floating window.')
  b.classList.toggle('on',followApp)
  b.setAttribute('aria-pressed',String(followApp))
  $('#pin').disabled=followApp
  if(followApp)$('#wide').classList.remove('on')
}
function applyChromeLang(){
  document.documentElement.lang=lang
  const lb=$('#langBtn')
  if(lb){lb.textContent=lang.toUpperCase();lb.title=isEn()?'Switch to Russian':'Переключить на английский'}
  renderDock()
  $('#pin').title=L('Поверх всех окон','Always on top')
  $('#wide').title=L('Широкий / компактный режим','Wide / compact mode')
  $('#mini').title=L('Свернуть в мини-индикатор','Collapse to mini bar')
  $('#close').title=L('Закрыть','Close')
  $('#reload').title=L('Обновить данные (F5)','Refresh (F5)')
  $('#miniExpand').title=L('Открыть панель Pure','Open Pure panel')
  renderTheme()
  $('#resizeGrip').title=L('Изменить размер окна','Resize window')
  $('#dlgCancel').textContent=L('Отмена','Cancel')
  document.querySelectorAll('#miniBar .grip').forEach(el=>el.title=L('Перетащить','Drag'))
  document.querySelectorAll('header .grip').forEach(el=>el.title=L('Перетащить окно','Drag window'))
}

let ICONS={}
const KIND_ICON={
  plan:'list-checks',environment:'square-terminal',developer:'code-xml',schema:'braces',catalog:'list-tree',rule:'book-marked',skill:'book-open-text',plugin:'blocks',mcp:'plug',hook:'webhook',
  cmd:'terminal',file_read:'file-text',file_edit:'file-diff',search:'search',
  agent:'bot',tool:'wrench',memory:'brain',compact:'archive',error:'circle-alert',system:'cpu'
}
const APP_ICON={Codex:'brand-openai',Antigravity:'brand-gemini','Claude Code':'brand-claude'}
const ic=(name,size=16)=>`<span class="ic" style="width:${size}px;height:${size}px">${ICONS[name]||''}</span>`

const BRAND_ALIASES={
  node:'nodedotjs',nodejs:'nodedotjs',node_repl:'nodedotjs',
  py:'python',python3:'python',pythonw:'python',pytest:'python',pip:'python',pip3:'python',mypy:'python',ruff:'python',uvicorn:'python',
  npx:'npm',pnpx:'pnpm',bunx:'bun',
  postgres:'postgresql',psql:'postgresql',pg_dump:'postgresql',sqlite3:'sqlite',mongosh:'mongodb',mongo:'mongodb','redis-cli':'redis',
  kubectl:'kubernetes',helm:'kubernetes',cargo:'rust',rustc:'rust',rustup:'rust',gofmt:'go',
  csc:'dotnet',msbuild:'dotnet','docker-compose':'docker',
  'google-drive':'googledrive','chrome-devtools':'googlechrome',
  tsc:'typescript',tsx:'typescript','ts-node':'typescript',ipython:'jupyter',
  gh:'github',glab:'gitlab'
}
const CMD_SKIP=new Set(['cd','set-location','sl','pushd','push-location','popd','pop-location','env','set','export','cls','clear'])
function cmdBrandKey(cmd){
  const parts=String(cmd||'').split(/\s*(?:&&|\|\||;|\r?\n)\s*/)
  for(const raw of parts){
    let seg=raw.trim().replace(/^&\s*/,'')
    while(/^(?:\$env:[a-z0-9_]+|[a-z_][a-z0-9_]*)=\S+\s+/i.test(seg))seg=seg.replace(/^(?:\$env:[a-z0-9_]+|[a-z_][a-z0-9_]*)=\S+\s+/i,'')
    if(!seg)continue
    const m=seg.match(/^"([^"]+)"|^'([^']+)'|^([^\s|]+)/)
    let tok=(m?.[1]||m?.[2]||m?.[3]||'').trim()
    if(!tok)continue
    const base=tok.split(/[\\/]/).pop().toLowerCase()
    if(CMD_SKIP.has(base))continue
    if(base.endsWith('.py'))return 'python'
    if(base.endsWith('.ts')||base.endsWith('.tsx'))return 'typescript'
    if(base.endsWith('.js')||base.endsWith('.mjs')||base.endsWith('.cjs'))return 'javascript'
    if(base.endsWith('.ipynb'))return 'jupyter'
    return base.replace(/\.(exe|cmd|bat|ps1)$/i,'')
  }
  return ''
}
function brandFor(item){
  let key=''
  if(item.kind==='cmd')key=cmdBrandKey(item.facts?.['Команда']||item.name||'')
  else if(['mcp','plugin','skill'].includes(item.kind))key=String(item.name).split(' · ')[0]
  key=key.toLowerCase().replace(/^mcp__|[-_]mcp$/g,'')
  const icon='brand-'+(BRAND_ALIASES[key]||key)
  return Object.hasOwn(ICONS,icon)?icon:''
}
function renderTile(item,cls,icSize=16){
  if((item.kind==='plugin'&&item.id==='pure')||(item.kind==='mcp'&&(item.plugin==='pure'||item.name==='pure · pure_inspector'||item.name==='pure'&&item.tools?.includes('pure_inspector'))))
    return `<span class="${cls}">${ic('pure-mark',icSize+3)}</span>`
  const brand=brandFor(item)
  if(brand&&(!item.logo||item.inheritedLogo))return `<span class="${cls} original">${ic(brand,icSize+4)}</span>`
  if(typeof item.logo==='string'&&SAFE_LOGO_RE.test(item.logo))return `<span class="${cls} original"><img src="${esc(item.logo)}" alt=""></span>`
  let k=item.kind==='mcp'?'brand-modelcontextprotocol':KIND_ICON[item.kind]||'wrench'
  if(item.kind==='rule'&&item.ruleScope==='project')k='folder-git-2'
  else if(item.kind==='rule'&&item.ruleScope==='plugin')k='scroll-text'
  return `<span class="${cls} t-${esc(item.kind)}">${ic(k,icSize)}</span>`
}

// The same source vocabulary is used in the inventory, session and timeline.
const sources={
  user:['user','Пользовательские','User-defined'],
  builtin:['cpu','Встроенные','Built-in'],
  external:['puzzle','Внешние','External'],
  unknown:['circle-dashed','Неизвестно','Unknown'],
  mixed:['layers','Разные источники','Multiple sources']
}
const scopes={
  global:['globe','Глобально','Global'],
  project:['folder-git-2','В проекте','Project'],
  local:['user','Лично в проекте','Personal in project'],
  session:['clock','В этой сессии','This session'],
  unknown:['circle-dashed','Неизвестно','Unknown'],
  mixed:['layers','Разные области','Multiple scopes']
}
const sourceOf=x=>Object.hasOwn(sources,x.provider)?x.provider:'unknown'
const scopeOf=x=>Object.hasOwn(scopes,x.appliesTo)?x.appliesTo:'unknown'
const sourceName=id=>L(...sources[id].slice(1))
const scopeName=id=>L(...scopes[id].slice(1))
function sourceTitle(x){
  const id=sourceOf(x)
  if(isEn()||id==='mixed')return sourceName(id)
  if(id==='unknown')return 'Источник неизвестен'
  if(x.kind==='rule')return {user:'Пользовательское',builtin:'Встроенное',external:'Внешнее'}[id]
  return {user:'Пользовательский',builtin:'Встроенный',external:'Внешний'}[id]
}
function scopeTitle(x){
  return scopeOf(x)==='unknown'?L('Область неизвестна','Unknown scope'):scopeName(scopeOf(x))
}
function sourceDetail(x){
  const parts=[]
  if(x.namespace)parts.push(x.namespace)
  if(x.plugin)parts.push(L('Плагин ','Plugin ')+x.plugin)
  if(['local','project'].includes(scopeOf(x))&&(x.projectSubpath||x.kind==='rule'))parts.push(x.projectSubpath||L('Корень проекта','Project root'))
  if(x.kind==='plugin'&&x.scope&&scopeOf(x)!=='project'&&!x.scope.startsWith('Встроен'))parts.push(x.scope)
  if(x.scope==='Общий ~/.agents')parts.push('~/.agents')
  if(x.kind==='mcp'&&!x.plugin&&x.path)parts.push(x.path.split(/[\\/]/).pop())
  return parts.join(' · ')
}
function originBadge(x){
  if(!x.provider&&!x.appliesTo)return ''
  if(sourceOf(x)==='unknown'&&scopeOf(x)==='unknown')return `<span class="origin-tag origin-unknown">${L('Не определено','Unknown')}</span>`
  return `<span class="origin-tag origin-${sourceOf(x)}">${esc(sourceTitle(x))}</span>${axisLabel(x,false)}`
}
function axisLabel(x,showProvider){
  const id=showProvider?sourceOf(x):scopeOf(x)
  const icon=(showProvider?sources:scopes)[id][0]
  return `<span class="axis-label axis-${id}">${ic(icon,13)}${esc(showProvider?sourceTitle(x):scopeTitle(x))}</span>`
}
function sourceHeader(id,title,count){
  return `<span class="source-heading origin-${id}">${ic((sources[id]||scopes[id])[0],15)}${esc(title)}<span>${count}</span></span>`
}
function matchesAxes(x,provider,scope){
  return (provider==='all'||provider===sourceOf(x))&&(scope==='all'||scope===scopeOf(x))
}

function isUsedInSession(x){
  return Boolean(x.here>0||(x.kind==='skill'&&(x.returned||x.inPrompt))||(x.kind==='rule'&&x.returned)||(x.kind==='hook'&&x.inPrompt))
}

function buildContextModel(rep){
  if(!rep?.id)return {hasLog:false,totalTokens:0,totalItems:0,usedItems:0,hasArchive:false,raw:{skillCatalog:null,mcpCatalog:null,agentSchemas:[]},groups:[]}
  const insts=rep?.instructions||[]
  const inv=rep?.inv||{}
  const hasLog=insts.some(x=>x.evidence==='log')
  const totalTokens=insts.filter(x=>!x.historical).reduce((s,x)=>s+(x.tokens||0),0)
  const picked=x=>hasLog?Boolean(x.inContext||x.here>0):Boolean(x.inContext||x.here>0||x.state==='on')
  const pickedTool=x=>Boolean(x.inContext||x.here>0)
  const normPath=p=>String(p||'').replaceAll('/','\\').toLowerCase()
  const normName=s=>String(s||'').toLowerCase().replace(/^mcp__/,'').replace(/[^a-zа-яё0-9]/g,'')
  const byScope=(a,b)=>scopeOf(a).localeCompare(scopeOf(b))||(a.projectSubpath||'').localeCompare(b.projectSubpath||'')||String(a.name||'').localeCompare(String(b.name||''))

  let skillCatalog=null,mcpCatalog=null
  const agentSchemas=[],mcpSchemas=[],ruleInsts=[],hookInsts=[],systemInsts=[],archiveInsts=[]
  insts.forEach((x,i)=>{
    if(x.historical){archiveInsts.push({...x,instIdx:i});return}
    if(x.kind==='rule'){ruleInsts.push({...x,instIdx:i});return}
    if(x.kind==='hook'){hookInsts.push({...x,instIdx:i});return}
    if(x.kind==='catalog'){
      if(/скилл|навык|skill/i.test(x.name||'')){if(skillCatalog==null)skillCatalog=i}
      else if(mcpCatalog==null)mcpCatalog=i
      return
    }
    if(x.kind==='schema'){
      if(x.evidence==='disk'){if(mcpCatalog==null)mcpCatalog=i}
      else if(/^Инструменты: mcp__|^Tools: mcp__/i.test(x.name||''))mcpSchemas.push({...x,instIdx:i})
      else agentSchemas.push(i)
      return
    }
    systemInsts.push({...x,instIdx:i})
  })

  const groups=[]

  // 1. Rules & instructions (grouped by scope)
  const allRules=[...ruleInsts]
  const ruleByInst=new Map(allRules.map(x=>[x.instIdx,x]))
  const ruleByPath=new Map()
  for(const x of allRules){if(x.filePath)ruleByPath.set(normPath(x.filePath),x)}
  ;(inv.rules||[]).forEach((r,i)=>{
    const match=(r.instructionIndex!=null&&ruleByInst.get(r.instructionIndex))||(r.path&&ruleByPath.get(normPath(r.path)))||null
    if(match){
      if(r.key&&!match.fileKey){match.invCat='rules';match.invIdx=i}
      if(r.manageable||r.pluginRule)match.editableRule=r.provider!=='builtin'
      if(r.returned)match.returned=true
      if(r.inPrompt)match.inPrompt=true
      if(r.here>0)match.here=(match.here||0)+r.here
      if(r.failed)match.failed=(match.failed||0)+r.failed
      if(r.jump&&!match.jump)match.jump=r.jump
      if(r.useJump&&!match.useJump)match.useJump=r.useJump
      if(['partial','limit','broken'].includes(r.state))match.state=r.state
      return
    }
    if(!picked(r)&&!r.manageable&&!r.pluginRule)return
    const added={...r,invCat:'rules',invIdx:i,evidence:r.inPrompt||r.returned?'log':r.here>0?'used':'disk'}
    if(r.path)ruleByPath.set(normPath(r.path),added)
    allRules.push(added)
  })
  const ruleTitles={
    global:L('Глобальные правила','Global rules'),
    project:L('Правила проекта','Project rules'),
    local:L('Личные правила проекта','Personal project rules'),
    session:L('Правила этой сессии','Session rules'),
    mixed:L('Правила разных областей','Rules with multiple scopes'),
    unknown:L('Правила без области','Rules of unknown scope')
  }
  for(const id of Object.keys(scopes)){
    const items=allRules.filter(x=>scopeOf(x)===id).sort(byScope)
    if(items.length)groups.push({id:'rules-'+id,cat:'rules',groupAxis:'scope',axisId:id,title:ruleTitles[id],items,defaultCollapsed:false,rawIndices:[]})
  }

  // 2. Tools & MCP (grouped by source; external first)
  const pickedMcp=[]
  const coveredMcpNames=new Set(),coveredSchemaIdxs=new Set()
  ;(inv.mcp||[]).forEach((m,i)=>{
    if(!picked(m))return
    const sIdx=m.schemaIndex!=null&&insts[m.schemaIndex]&&!insts[m.schemaIndex].historical?m.schemaIndex:null
    if(sIdx!=null)coveredSchemaIdxs.add(sIdx)
    coveredMcpNames.add(normName(m.name))
    if(m.full)coveredMcpNames.add(normName(m.full))
    const tokens=(sIdx!=null&&insts[sIdx].tokens)||m.tokens||0
    const evidence=sIdx!=null?'schema':m.listed?'catalog':m.here>0?'used':'disk'
    pickedMcp.push({...m,invCat:'mcp',invIdx:i,schemaIndex:sIdx,tokens,evidence})
  })
  for(const ms of mcpSchemas){
    if(coveredSchemaIdxs.has(ms.instIdx))continue
    const cleanName=String(ms.name||'').replace(/^Инструменты: mcp__|^Tools: mcp__/i,'')
    const key=normName(cleanName)
    if(coveredMcpNames.has(key)){
      const target=pickedMcp.find(m=>m.schemaIndex==null&&(normName(m.name)===key||normName(m.full)===key))
      if(target){
        target.schemaIndex=ms.instIdx
        target.tokens=ms.tokens||target.tokens||0
        target.evidence='schema'
      }
      continue
    }
    pickedMcp.push({...ms,kind:'mcp',name:cleanName,evidence:'schema'})
  }
  const mcpTitles={
    external:L('Внешние MCP-серверы','External MCP servers'),
    builtin:L('Встроенные MCP-серверы','Built-in MCP servers'),
    user:L('Пользовательские MCP-серверы','User-defined MCP servers'),
    unknown:L('MCP без установленного источника','MCP servers of unknown origin')
  }
  let mcpCatalogAttached=false
  for(const id of ['external','builtin','user','unknown']){
    const items=pickedMcp.filter(x=>sourceOf(x)===id).sort(byScope)
    if(!items.length)continue
    const rawIndices=!mcpCatalogAttached&&mcpCatalog!=null?[mcpCatalog]:[]
    if(rawIndices.length)mcpCatalogAttached=true
    groups.push({id:'mcp-'+id,cat:'mcp',groupAxis:'source',axisId:id,title:mcpTitles[id],items,defaultCollapsed:id==='unknown',rawIndices})
  }
  if(!mcpCatalogAttached&&mcpCatalog!=null){
    groups.push({id:'mcp-catalog',cat:'mcp',groupAxis:'source',axisId:'mixed',title:L('Каталог MCP-серверов','MCP servers catalog'),items:[{...insts[mcpCatalog],instIdx:mcpCatalog}],defaultCollapsed:false,rawIndices:[]})
  }

  const pickedTools=[]
  ;(inv.tools||[]).forEach((t,i)=>{
    if(pickedTool(t))pickedTools.push({...t,invCat:'tools',invIdx:i,evidence:t.listed?'schema':'used'})
  })
  const otherTools=pickedTools.filter(t=>sourceOf(t)!=='builtin')
  for(const id of ['unknown','external','user','mixed']){
    const items=otherTools.filter(t=>sourceOf(t)===id)
    if(items.length)groups.push({id:'agent-tools-'+id,cat:'tools',groupAxis:'source',axisId:id,
      title:id==='unknown'?L('Инструменты без установленного источника','Tools of unknown origin'):sourceName(id)+L(' инструменты',' tools'),
      items,defaultCollapsed:true,rawIndices:[]})
  }
  const builtins=pickedTools.filter(t=>sourceOf(t)==='builtin')
  if(builtins.length){
    builtins.sort((a,b)=>(b.here||0)-(a.here||0)||String(a.name||'').localeCompare(String(b.name||'')))
    groups.push({id:'agent-tools',cat:'tools',groupAxis:'source',axisId:'builtin',title:L('Встроенные инструменты агента','Built-in agent tools'),items:builtins,defaultCollapsed:true,rawIndices:agentSchemas})
  }else if(agentSchemas.length){
    const schemaItems=agentSchemas.map(i=>({...insts[i],instIdx:i}))
    groups.push({id:'agent-tools',cat:'tools',groupAxis:'source',axisId:'builtin',title:L('Встроенные инструменты агента','Built-in agent tools'),items:schemaItems,defaultCollapsed:true,rawIndices:[]})
  }

  // 3. Skills (loaded in chat first, then catalog/disk grouped by source)
  const pickedSkills=[]
  ;(inv.skills||[]).forEach((sk,i)=>{
    if(picked(sk)||sk.manageable)pickedSkills.push({...sk,invCat:'skills',invIdx:i,evidence:sk.returned||sk.inPrompt?'log':sk.listed?'catalog':sk.here>0?'used':'disk'})
  })
  const loadedSkills=pickedSkills.filter(x=>x.returned||x.inPrompt).sort(byScope)
  const restSkills=pickedSkills.filter(x=>!(x.returned||x.inPrompt))
  let skillCatalogAttached=false
  if(loadedSkills.length){
    const rawIndices=skillCatalog!=null?[skillCatalog]:[]
    if(rawIndices.length)skillCatalogAttached=true
    groups.push({id:'skills-loaded',cat:'skills',groupAxis:'loaded',axisId:'loaded',title:L('Навыки, загруженные в чат','Skills loaded in chat'),items:loadedSkills,defaultCollapsed:false,loadedHighlight:true,rawIndices})
  }
  const skillTitles={
    user:L('Пользовательские навыки','User-defined skills'),
    external:L('Внешние навыки (плагины)','External skills (plugins)'),
    builtin:L('Встроенные навыки','Built-in skills'),
    unknown:L('Навыки без источника','Skills of unknown origin')
  }
  for(const id of ['user','external','builtin','unknown']){
    const items=restSkills.filter(x=>sourceOf(x)===id).sort(byScope)
    if(!items.length)continue
    const rawIndices=!skillCatalogAttached&&skillCatalog!=null?[skillCatalog]:[]
    if(rawIndices.length)skillCatalogAttached=true
    groups.push({id:'skills-'+id,cat:'skills',groupAxis:'source',axisId:id,title:skillTitles[id],items,defaultCollapsed:items.length>5||id==='unknown',rawIndices})
  }
  if(!skillCatalogAttached&&skillCatalog!=null){
    groups.push({id:'skills-catalog',cat:'skills',groupAxis:'source',axisId:'mixed',title:L('Каталог навыков','Skills catalog'),items:[{...insts[skillCatalog],instIdx:skillCatalog}],defaultCollapsed:false,rawIndices:[]})
  }

  // 4. Hooks (grouped by source)
  const pickedHooks=[]
  const seenHookPaths=new Set(),seenHookNames=new Set()
  ;(inv.hooks||[]).forEach((h,i)=>{
    if(!picked(h))return
    if(h.path)seenHookPaths.add(normPath(h.path))
    seenHookNames.add(String(h.name||'').toLowerCase())
    pickedHooks.push({...h,invCat:'hooks',invIdx:i,evidence:h.inPrompt?'log':h.here>0?'used':'disk'})
  })
  for(const hi of hookInsts){
    if(hi.filePath&&seenHookPaths.has(normPath(hi.filePath)))continue
    if(!hi.filePath&&seenHookNames.has(String(hi.name||'').toLowerCase()))continue
    pickedHooks.push({...hi})
  }
  const hookTitles={
    external:L('Внешние хуки','External hooks'),
    user:L('Пользовательские хуки','User-defined hooks'),
    builtin:L('Встроенные хуки','Built-in hooks'),
    unknown:L('Хуки без источника','Hooks of unknown origin')
  }
  for(const id of ['external','user','builtin','unknown']){
    const items=pickedHooks.filter(x=>sourceOf(x)===id).sort(byScope)
    if(items.length)groups.push({id:'hooks-'+id,cat:'hooks',groupAxis:'source',axisId:id,title:hookTitles[id],items,defaultCollapsed:items.length>5||id==='unknown',rawIndices:[]})
  }

  // 5. System, memory & environment
  if(systemInsts.length){
    groups.push({id:'system-context',cat:'system',groupAxis:'system',axisId:'builtin',title:L('Система, память и окружение','System, memory & environment'),items:systemInsts,defaultCollapsed:false,rawIndices:[]})
  }

  // 6. Archive before compaction
  if(archiveInsts.length){
    groups.push({id:'archive',cat:'archive',groupAxis:'archive',axisId:'unknown',title:L('Архив до сжатия','Before compaction'),items:archiveInsts,defaultCollapsed:true,rawIndices:[]})
  }

  const totalItems=groups.reduce((s,g)=>s+g.items.length,0)
  const usedItems=groups.reduce((s,g)=>s+g.items.filter(isUsedInSession).length,0)
  return {hasLog,totalTokens,totalItems,usedItems,hasArchive:archiveInsts.length>0,raw:{skillCatalog,mcpCatalog,agentSchemas},groups}
}

function filterContextGroups(model,{mode='session',cat='all',source='all',scope='all',query=''}={}){
  const q=String(query||'').trim().toLowerCase()
  const out=[]
  for(const g of model.groups){
    if(cat!=='all'&&g.cat!==cat)continue
    const items=g.items.filter(x=>(mode!=='used'||isUsedInSession(x))&&matchesAxes(x,source,scope)&&(!q||[
      g.title,x.name,trText(x.name),x.desc,x.descEn,x.scope,trText(x.scope),
      sourceTitle(x),scopeTitle(x),sourceDetail(x),x.path,x.filePath,x.plugin,...(x.tools||[])
    ].join(' ').toLowerCase().includes(q)))
    if(items.length)out.push({...g,items})
  }
  const filtered=mode==='used'||cat!=='all'||source!=='all'||scope!=='all'||Boolean(q)
  const autoExpand=mode==='used'||Boolean(q)||source!=='all'||scope!=='all'||cat==='archive'||(cat!=='all'&&out.length===1)
  return {groups:out,filtered,autoExpand}
}
// END_CONTEXT_MODEL

const lastHtml=new WeakMap()
function setIfChanged(el,html){
  if(lastHtml.get(el)!==html){el.innerHTML=html;lastHtml.set(el,html)}
}

let seq=0,pending={},toastTimer,pointerDown=false,deferredSnap=null
let sessions=[],running={},app='Antigravity',rep=null,loadErr=''
let tab='chat',invCat='all',invSource='all',invScope='all',invQuery='',sessQuery=''
let ctxFilters=false,invFilters=false,lastDeleted=null,writing=false
let ctxMode='session',ctxCat='all',ctxSource='all',ctxScope='all',ctxQuery=''
const ctxCollapsedOverrides=new Map()
const collapsedInventory=new Set()
let returnTop=0
let expandedMsgs=new Set(),collapsedTools=new Set(),msgFilter={}
const openCalls=new Set(), rawCalls=new Set()
let overlay=null,dirty=false,editState=null,followApp=false,serial=0
let followSession=true,pinnedId=embeddedThread,pendingApp=''
const systemTheme=matchMedia('(prefers-color-scheme: dark)')
let theme='system'
function renderTheme(){
  const dark=window.pureHostDark?.()??(theme==='system'?systemTheme.matches:theme==='dark')
  document.documentElement.dataset.theme=dark?'dark':'light'
  const label={system:L('Системная','System'),dark:L('Тёмная','Dark'),light:L('Светлая','Light')}[theme]
  $('#theme').title=L('Тема: ','Theme: ')+label+L('. Нажмите для смены','. Click to switch')
  $('#theme').textContent={system:'◐',light:'☀',dark:'☾'}[theme]
}
systemTheme.addEventListener('change',renderTheme)
$('#theme').onclick=()=>{
  const cycle=systemTheme.matches?['system','light','dark']:['system','dark','light']
  theme=cycle[(cycle.indexOf(theme)+1)%cycle.length]
  renderTheme()
}
renderTheme()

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

document.addEventListener('pointerdown',()=>{if($('#toast').textContent)$('#toast').textContent=''},true)
function toast(msg){
  $('#toast').textContent=msg
  clearTimeout(toastTimer)
  toastTimer=setTimeout(()=>$('#toast').textContent='',4000)
}
function api(op,data={}){
  if(embedded){
    if(!['list','inspect','poll','read','save','create','delete','restore'].includes(op))return Promise.reject(Error(L('Только чтение','Read only')))
    if(op!=='list'){
      const targetId=data.id||rep?.id||embeddedThread||''
      data={...data,app:window.purePreferredApp,id:targetId,empty:!targetId}
    }
  }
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
  if(m.backendExited){toast(L('Бэкенд Pure завершился. Перезапустите приложение.','Pure backend exited. Please restart the app.'));return}
  if(!embedded&&m.dock!==undefined){
    lastDockRaw=m.dock
    followApp=m.dock!=='Свободно'
    renderDock()
    pendingApp=followSession&&followApp&&m.activeApp&&m.activeApp!==app?m.activeApp:''
    if(rep&&pendingApp&&!dirty&&!overlay&&!$('#dlg').open&&!Object.keys(pending).length)switchApp(pendingApp)
    return
  }
  const h=pending[m.seq];delete pending[m.seq]
  if(h)m.error?h.reject(Error(m.error)):h.resolve(m.result)
})

function setupChromeIcons(){
  $('#miniLogo').innerHTML=ic('pure-mark',16)
  $('#miniArrow').innerHTML=ic('chevron-up',15)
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
$('#miniExpand').onclick=()=>host('expand')
$('#followSession').onclick=async()=>{
  if(writing||!rep||overlay||dirty||$('#dlg').open)return
  if(!followSession){
    followSession=true
    pinnedId=''
    await refresh()
  }else if(rep.id){
    followSession=false
    pinnedId=rep.id
    pendingApp=''
    ++serial;deferredSnap=null
    renderHeader()
  }
}
$('#langBtn').onclick=()=>{
  lang=lang==='ru'?'en':'ru'
  applyChromeLang()
  draw(true)
  if(!embedded)api('set_lang',{lang}).catch(()=>{})
}
$('#appTabs').addEventListener('click',e=>{
  const b=e.target.closest('[data-app]')
  if(!embedded&&b&&b.dataset.app!==app)switchApp(b.dataset.app)
})
$('#navSeg').addEventListener('click',async e=>{
  const b=e.target.closest('[data-nav]')
  if(!b)return
  if(!await guardDirty())return
  overlay=null;editState=null;tab=b.dataset.nav;draw()
})

function askDialog({title,note='',diff='',review=false,inputVal=null,okText=L('Сохранить','Save')}){
  const d=$('#dlg')
  if(d.open)d.close('')
  $('#dlgTitle').textContent=title
  $('#dlgNote').textContent=note
  $('#dlgOk').textContent=okText
  $('#dlgBody').innerHTML=diff?`<pre>${review?reviewLines(diff.split('\n')):esc(diff)}</pre>`:inputVal!=null?`<input id="dlgInput" type="number" min="4000" max="10000000" step="1000" value="${esc(inputVal)}" required>`:''
  d.returnValue='';d.showModal()
  if(inputVal!=null)setTimeout(()=>$('#dlgInput')?.select(),20)
  return new Promise(done=>{
    d.onclose=()=>done(d.returnValue==='ok'?(inputVal!=null?$('#dlgInput').value:true):false)
    $('#dlgCancel').onclick=()=>d.close('')
  })
}

async function guardDirty(){
  if(writing)return false
  if(!dirty)return true
  const discard=await askDialog({title:L('Отменить несохранённые правки?','Discard unsaved changes?'),note:editState?.path||'',okText:L('Отменить','Discard')})
  if(!discard)return false
  dirty=false;host('clean');return true
}

function sessionMode(){
  if(!followSession)return rep?.id?L('Закреплено','Pinned'):L('Чат недоступен','Chat unavailable')
  if(rep?.selection==='waiting')return L('Ожидание журнала','Waiting for log')
  if(rep?.selection==='host')return L('Активный чат','Active chat')
  if(rep?.selection==='ambiguous')return L('Несколько чатов','Multiple chats')
  if(rep?.selection==='event')return L('По событию','By event')
  return L('По активности','By activity')
}

function renderHeader(){
  const apps=['Codex','Antigravity','Claude Code']
  setIfChanged($('#appTabs'),apps.map(a=>`<button class="app-btn ${a===app?'active':''}" title="${esc(a)}" data-app="${esc(a)}">
    ${ic(APP_ICON[a],13)}<span>${esc(a)}</span><i class="dot ${running[a]?'live':''}"></i>
  </button>`).join(''))

  const navs=[
    ['chat','message-square',L('Лента чата','Timeline'),L('Лента','Timeline')],
    ['context','book-open-text',L('Контекст','Context'),L('Контекст','Context')],
    ['connected','layers',L('Подключено','Connected'),L('Подключено','Connected')],
    ['sessions','folder-open',L('Чаты','Chats'),L('Чаты','Chats')]
  ]
  setIfChanged($('#navSeg'),navs.map(([id,ico,lbl,shortLbl])=>`<button class="seg-btn ${tab===id&&!overlay?'active':''}" data-nav="${id}" title="${esc(lbl)}">
    ${ic(ico,14)}<span class="tab-full">${lbl}</span><span class="tab-short">${shortLbl}</span>
  </button>`).join(''))

  $('#cwdFoot').textContent=embedded?rep?.session?.title||'':rep?.cwd?rep.cwd:`${app} · ${L('глобальная конфигурация','global configuration')}`
  $('#miniDot').className='dot '+(running[app]?'live':'')
  $('#miniApp').textContent=app
  const follow=$('#followSession')
  const title=trText(rep?.session?.title)
  follow.disabled=!rep||!!overlay||(!rep.id&&followSession)
  follow.setAttribute('aria-pressed',String(!followSession))
  follow.title=(followSession?L('Закрепить чат','Pin chat'):L('Следовать за активностью','Follow activity'))+(title?' · '+title:'')
  setIfChanged(follow,ic(followSession?'refresh-cw':'pin',12)+sessionMode())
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
      <div class="sess-kicker">${ic(APP_ICON[app],11)} ${esc(app)} ${s.time?'· '+relTime(s.time):cnt?`· ${cnt} ${L('сообщ.','msgs')}`:''}</div>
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
  const pctCls=(pct>=85?'bad':pct>=60?'warn':'')+(pct>=100?' sm':'')
  const pctText=c.pct!=null?(c.guess?'≈':'')+(c.pct>999?'>999%':c.pct+'%'):'—'
  const cachePct=c.used&&c.cached!=null?Math.round(c.cached/c.used*100):null

  return `<div class="ctx-hero full">
    <div class="ctx-top">
      <div class="ring-box ${pctCls}" role="img" aria-label="${L('Занято','Used')} ${pctText}">
        <svg viewBox="0 0 64 64" fill="none" stroke-width="3.5" aria-hidden="true">
          <circle cx="32" cy="32" r="29" stroke="var(--track)"/>
          ${c.pct>0?`<circle cx="32" cy="32" r="29" pathLength="100" stroke="currentColor"
            stroke-linecap="round" transform="rotate(-90 32 32)" stroke-dasharray="${Math.min(100,pct)} 100"/>`:''}
        </svg>
        <span class="ring-pct">${pctText}</span>
      </div>
      <div class="ctx-summary">
        <div class="ctx-title-row">
          <div class="ctx-total" title="${esc(trText(c.limitSource||''))}">${c.used!=null?num(used):'—'} <span>${L('из','of')} ${c.guess?'≈':''}${num(limit)} ${L('токенов','tokens')}</span></div>
          ${!embedded&&c.model?`<button class="pill-btn" data-act="limit">${L('Лимит','Limit')}</button>`:''}
        </div>
        <div class="ctx-bar-wrap">
          <div class="ctx-note">${c.used!=null?L('По данным последнего запроса','Based on last reported request'):L('В журнале нет актуального замера','No recent usage sample in log')}</div>
        </div>
      </div>
    </div>
    <div class="ctx-grid">
      <button type="button" class="ctx-cell ctx-cell-btn" data-open-ctx="1" title="${L('Открыть вкладку «Контекст»: все инструкции, правила, навыки и инструменты этой сессии.','Open Context tab: all instructions, rules, skills, and tools picked up by this session.')}">
        <div class="ctx-cell-lbl">${L('Инструкции','Instructions')}<span class="ctx-cell-go">${ic('arrow-up-right',12)}</span></div>
        <div class="ctx-cell-val">${base?'≈'+shortTok(base):'—'}</div>
        <div class="ctx-cell-sub">${base?basePct+'% · '+L('база','base'):L('подробнее','details')}</div>
      </button>
      <div class="ctx-cell" title="${L('Диалог, файлы и результаты вызовов (вход за вычетом базовых инструкций).','Dialogue, files, and tool outputs (input minus base instructions).')}">
        <div class="ctx-cell-lbl">${L('Диалог и файлы','Chat & files')}</div>
        <div class="ctx-cell-val">${c.used!=null?(base?'≈':'')+shortTok(chatTok):'—'}</div>
        <div class="ctx-cell-sub">${c.used!=null?chatPct+'% · '+L('история','history'):L('нет замера','no data')}</div>
      </div>
      <div class="ctx-cell" title="${L('Остаток до лимита контекстного окна.','Remaining headroom before context limit.')}">
        <div class="ctx-cell-lbl">${L('Свободно','Free')}</div>
        <div class="ctx-cell-val">${c.pct!=null?(c.guess?'≈':'')+shortTok(freeTok):'—'}</div>
        <div class="ctx-cell-sub">${c.pct!=null?freePct+'% '+L('до лимита','remaining'):L('нет замера','no data')}</div>
      </div>
      ${cachePct!=null?`<div class="ctx-cell" title="${L('Доля входных токенов из кэша. Они входят в общий объём.','Share of input tokens served from cache (included in total input).')}">
        <div class="ctx-cell-lbl">${L('Из кэша','Cached')}</div>
        <div class="ctx-cell-val">${cachePct!=null?cachePct+'%':'—'}</div>
        <div class="ctx-cell-sub">${c.cached?shortTok(c.cached)+' '+L('из кэша','cached'):L('нет замера','no data')}</div>
      </div>`:''}
    </div>
    <div class="ctx-tags">
      ${c.model?`<span class="meta-pill">${ic(APP_ICON[app],12)}<b>${esc(c.model)}</b></span>`:''}
      ${rep.compactions?`<span class="meta-pill" style="color:var(--amber);border-color:#fde2bf">${ic('archive',12)}${L('Сжатий','Compactions')}: <b>${rep.compactions}</b></span>`:''}
      ${quotaPills(c.quotas)}
    </div>
  </div>`
}

function ctxGroupHeader(g){
  if(g.loadedHighlight)return `<span class="source-heading origin-loaded">${ic('circle-check',15)}${esc(g.title)}<span>${g.items.length}</span></span>`
  if(g.cat==='archive')return `<span class="source-heading origin-unknown">${ic('archive',15)}${esc(g.title)}<span>${g.items.length}</span></span>`
  if(g.cat==='system')return `<span class="source-heading origin-builtin">${ic('cpu',15)}${esc(g.title)}<span>${g.items.length}</span></span>`
  return sourceHeader(g.axisId,g.title,g.items.length)
}

function rawPillLabel(entry){
  const name=trText(entry.name||'')
  let short=name.replace(/^Инструменты:\s*|^Tools:\s*/i,'').replace(/^mcp__/i,'MCP · ')
  if(/каталог скиллов|каталог навыков|skills catalog/i.test(short))short=L('Каталог навыков','Skills catalog')
  else if(/каталог отложенных|deferred tools|схемы mcp|mcp server schemas/i.test(short))short=L('Каталог MCP','MCP catalog')
  return short+(entry.tokens?` · ≈${shortTok(entry.tokens)}`:'')
}

function renderContextRow(x,g){
  const title=trText(x.name).replace(/^Инструменты: mcp__|^Tools: mcp__/i,'MCP · ').replace(/^Каталог скиллов$/,'Каталог навыков')
  const meta=[]
  const detail=sourceDetail(x)
  if(detail)meta.push(esc(detail))
  if(x.kind==='rule'&&x.origins?.length)meta.push(esc([...new Set(x.origins.map(o=>o.projectSubpath||scopeTitle(o)))].join(', ')))
  if(x.tokens)meta.push(`≈${shortTok(x.tokens)} ${L('ток.','tok.')}`)
  if(x.evidence==='schema')meta.push(L('схема в журнале','logged schema'))
  else if(x.evidence==='catalog')meta.push(L('в каталоге сессии','in session catalog'))
  else if(x.evidence==='log')meta.push(x.historical?L('архив','archived'):L('в журнале','in log'))
  else if(x.evidence==='estimate')meta.push(L('оценка по первому запросу','first-turn estimate'))
  else if(x.evidence==='disk')meta.push(L('на диске','on disk'))
  else if(x.evidence==='used')meta.push(L('вызов в журнале','logged call'))
  if(x.state==='empty')meta.push(L('Пустой файл','Empty file'))
  if(x.returned)meta.push(`<span class="used-dot">${L('текст получен','text loaded')}</span>`)
  if(x.inPrompt&&x.kind!=='rule')meta.push(`<span class="used-dot">${L('в сообщении','in prompt')}</span>`)
  if(x.state==='partial')meta.push(L('частично по лимиту','truncated by limit'))
  if(x.state==='limit')meta.push(L('за лимитом','over limit'))
  if(x.state==='broken')meta.push(L('файл недоступен','file missing'))
  if(x.state==='manual')meta.push(x.kind==='rule'?L('прочитано отдельно','read separately'):L('вручную','manual'))
  if(x.state==='off')meta.push(`<span class="off-tag">${L('выключен','disabled')}</span>`)
  if(x.here>0)meta.push(`<span class="used-dot">${x.kind==='rule'?L('чтений','reads'):x.kind==='hook'?L('запусков','runs'):L('вызовов','calls')}: ${x.here}</span>`)
  if(x.failed)meta.push(`<span class="inv-errors">${L('ошибок','failed')}: ${x.failed}</span>`)
  const jump=x.useJump||x.jump
  if(jump)meta.push(`<button class="jump" data-jump="${esc(jump)}">${L('К событию','Jump to call')}</button>`)

  let badge=''
  if(g.groupAxis==='scope')badge=axisLabel(x,true)
  else if(g.groupAxis==='source')badge=axisLabel(x,false)
  else if(g.groupAxis==='loaded')badge=originBadge(x)
  else if(g.groupAxis==='archive')badge=x.kind==='rule'?originBadge(x):axisLabel(x,true)
  else if(x.provider&&x.provider!=='builtin')badge=axisLabel(x,true)

  const filePath=x.filePath||x.path
  const desc=x.kind==='rule'&&filePath?displayPath(filePath):
    x.invCat!=null?(x.instructionIndex!=null&&x.logOnly?L('Текст сохранён в журнале сессии','Instruction recorded in the session log'):isEn()?(x.descEn||x.desc):x.desc):
    trText(x.sub||'')
  const actionAttr=x.schemaIndex!=null&&!x.key?`data-inst="${x.schemaIndex}"`:x.invCat!=null?`data-inv="${x.invCat}:${x.invIdx}"`:`data-inst="${x.instIdx}"`
  return `<div class="cat-item" role="button" tabindex="0" ${actionAttr}>
    ${renderTile(x,'cat-logo',20)}
    <div class="cat-body">
      <div class="cat-name"><span>${esc(title)}</span>${badge}</div>
      ${desc?`<div class="cat-desc">${esc(desc)}</div>`:''}
      ${meta.length?`<div class="cat-meta">${meta.join(' · ')}</div>`:''}
    </div>
    <div class="cat-act"><span style="color:var(--muted)">${ic(x.manageable||x.editableRule||x.pluginRule&&x.provider==='external'?'pencil':'chevron-right',15)}</span></div>
  </div>`
}

function displayPath(path){
  const value=String(path).replaceAll('\\','/')
  const home=value.match(/\/(\.codex|\.agents|\.gemini|\.claude)\//i)
  const cwd=(rep.cwd||'').replaceAll('\\','/')
  if(cwd&&value.toLowerCase().startsWith(cwd.toLowerCase()+'/'))return './'+value.slice(cwd.length+1)
  if(home&&rep.ruleTargets?.some(t=>t.scope==='global'&&t.path.replaceAll('\\','/').startsWith(value.slice(0,home.index+1))))return '~'+value.slice(home.index)
  return value.replace(/^(?:[a-z]:\/Users|\/home|\/Users)\/[^/]+\//i,'~/')
}

function renderContextResults(model){
  const m=model||buildContextModel(rep)
  const {groups,filtered,autoExpand}=filterContextGroups(m,{mode:ctxMode,cat:ctxCat,source:ctxSource,scope:ctxScope,query:ctxQuery})
  if(!groups.length){
    if(!rep.id&&!filtered)return `<div class="empty">${L('Выберите сессию, чтобы увидеть, что доступно и подхвачено в ней.','Select a session to see what is available and picked up in it.')}<br><button data-jump-sess="1" class="inventory-link">${L('Выбрать чат','Choose chat')}</button></div>`
    const hasSubFilter=ctxCat!=='all'||ctxSource!=='all'||ctxScope!=='all'||Boolean(ctxQuery.trim())
    const msg=hasSubFilter?L('Нет совпадений по выбранным фильтрам.','No matches for current filters.'):
      ctxMode==='used'?L('В этой сессии пока нет вызовов, чтений навыков и запусков хуков.','No calls, skill reads, or hook runs recorded in this session yet.'):
      L('Для этой сессии не найдено инструкций и подхваченных инструментов.','No instructions or picked-up tools found for this session.')
    return `<div class="empty">${msg}${hasSubFilter?`<br><button data-clear-ctx class="inventory-link">${L('Сбросить фильтры','Clear filters')}</button>`:''}</div>`
  }
  const insts=rep.instructions||[]
  return groups.map(g=>{
    const open=ctxCollapsedOverrides.has(g.id)?!ctxCollapsedOverrides.get(g.id):(autoExpand?true:!g.defaultCollapsed)
    const pills=(g.rawIndices||[]).filter(idx=>insts[idx]).map(idx=>{
      const entry=insts[idx]
      return `<button class="raw-pill" data-inst="${idx}" title="${esc(trText(entry.name)+(entry.tokens?` · ≈${num(entry.tokens)} ${L('ток.','tok.')}`:''))}">${ic('braces',12)}${esc(rawPillLabel(entry))}</button>`
    }).join('')
    return `<section class="cat-sec ctx-sec">
      <div class="ctx-sec-bar">
        <button class="cat-head" data-ctx-group="${esc(g.id)}" aria-expanded="${open}">
          ${ctxGroupHeader(g)}${ic(open?'chevron-up':'chevron-down',14)}
        </button>
        ${pills?`<div class="raw-pills">${pills}</div>`:''}
      </div>
      ${open?`<div class="cat-grid">${g.items.map(x=>renderContextRow(x,g)).join('')}</div>`:''}
    </section>`
  }).join('')
}

function renderContext(){
  const m=buildContextModel(rep)
  if(ctxCat==='archive'&&!m.hasArchive)ctxCat='all'
  const cats=[
    ['all',L('Все','All')],
    ['rules',L('Правила','Rules')],
    ['mcp','MCP'],
    ['tools',L('Инструменты','Tools')],
    ['skills',L('Навыки','Skills')],
    ['hooks',L('Хуки','Hooks')],
    ['system',L('Система','System')]
  ]
  if(m.hasArchive)cats.push(['archive',L('Архив','Archive')])
  function filter(id,label,choices,current){
    return `<label class="axis-filter ${current==='all'?'':'filtered'}">
      <span>${label}</span>
      <select id="${id}" aria-label="${label}">
        <option value="all">${L('Все','All')}</option>
        ${Object.entries(choices).filter(([key])=>key!=='mixed').map(([key,[,ru,en]])=>
          `<option value="${key}" ${key===current?'selected':''}>${L(ru,en)}</option>`).join('')}
      </select>
    </label>`
  }
  const evBadge=m.hasLog
    ?`<span class="ctx-ev-pill log">${L('По журналу сессии','From session log')}</span>`
    :`<span class="ctx-ev-pill disk" title="${esc(L('Оценка по файлам на диске, без стартового промпта в журнале','Estimated from disk files. No initial prompt in log.'))}">${L('На диске и оценка','On disk & estimate')}</span>`
  const evHint=m.hasLog
    ?L('Всё, что агент может использовать и что подхвачено конкретно в этой сессии.','Everything available to the agent and picked up specifically in this session.')
    :L(`Журнал ${app} не хранит стартовый промпт: показаны подтверждённые события чата, активные файлы с диска и оценка.`,
       `The ${app} log omits initial prompt blocks: showing confirmed chat events, active disk files, and estimate.`)
  const modeTabs=[
    ['session',L('В сессии','In session'),m.totalItems,evHint],
    ['used',L('Использовано','Used'),m.usedItems,L('Вызовы, чтения навыков/правил и запуски хуков в этой сессии, включая ошибки.','Calls, skill/rule reads, and hook runs in this session, including failures.')]
  ]
  return `<div class="ctx-controls">
    <div class="inv-modes">${modeTabs.map(([id,label,cnt,hint])=>`<button data-cmode="${id}" aria-pressed="${ctxMode===id}" title="${esc(hint)}">${label}<span>${cnt}</span></button>`).join('')}</div>
    <div class="ctx-head-bar">
      <div class="inv-info grow">
        ${ic(APP_ICON[app],13)}
        <button data-jump-sess="1" class="cut" title="${esc(rep.session?.title||app)}">${esc(rep.id?trText(rep.session?.title)||app:L('Выбрать чат','Choose chat'))}</button>
      </div>
      <div class="row" style="gap:5px;flex:none">
        ${m.totalTokens?`<span class="tok-pill">≈${shortTok(m.totalTokens)} ${L('ток.','tok.')}</span>`:''}
        ${evBadge}
      </div>
    </div>
    <div class="row">
      <label class="search-pill grow">${ic('search',16)}<input id="ctxSearch" type="search" aria-label="${L('Поиск по контексту','Search session context')}" placeholder="${L('Поиск инструкций, MCP, навыков…','Search rules, MCP, skills…')} · Ctrl+F" value="${esc(ctxQuery)}"></label>
      <button class="filter-toggle icon-btn" data-filters="ctx" aria-expanded="${ctxFilters}" title="${L('Фильтры','Filters')}" aria-label="${L('Фильтры','Filters')}">${ic('sliders-horizontal',16)}${[ctxSource,ctxScope].filter(x=>x!=='all').length||''}</button>
    </div>
    <div class="axis-filters" ${ctxFilters?'':'hidden'}>
      ${filter('ctxSource',L('Источник','Origin'),sources,ctxSource)}
      ${filter('ctxScope',L('Область','Scope'),scopes,ctxScope)}
    </div>
    <div class="chips">${cats.map(([id,l])=>`<button class="chip ${ctxCat===id?'active':''}" aria-pressed="${ctxCat===id}" data-ccat="${id}">${l}</button>`).join('')}</div>
  </div>

  ${ctxCat==='rules'&&rep.ruleTargets?.length?`<div class="rule-actions">
    <button class="btn-soft" data-new-rule>＋ ${L('Добавить инструкцию','Add instruction')}</button>

  </div>`:''}
  ${lastDeleted?.id===rep.id?`<div class="undo-row"><span class="cut" title="${esc(lastDeleted.backup)}">${esc(lastDeleted.name)} · ${L('удалён','deleted')}</span><button class="btn-soft" data-undo>${L('Восстановить','Restore')}</button></div>`:''}
  <div id="ctxResults">${renderContextResults(m)}</div>`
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
  skill:['Навыки','Skills','book-open-text'],rule:['Инструкции','Rules','book-marked'],mcp:['MCP','MCP','plug'],
  file_read:['Чтение','Reads','file-text'],file_edit:['Правки','Edits','file-diff'],cmd:['Команды','Commands','terminal'],
  search:['Поиск','Search','search'],agent:['Субагенты','Subagents','bot'],hook:['Хуки','Hooks','webhook'],
  plan:['План','Plan','list-checks'],compact:['Сжатие','Compaction','archive'],other:['Прочее','Other','wrench'],
  system:['Система','System','cpu'],tool:['Инструменты','Tools','wrench'],
  errors:['Ошибки','Errors','circle-alert']
}
function groupOf(c){
  if(['system','developer','environment','memory'].includes(c.kind))return 'system'
  if(['catalog','schema'].includes(c.kind)){
    if(/скилл|навык|skill/i.test(c.name))return 'skill'
    return /mcp__|отложенных инструментов/i.test(c.name)?'mcp':'tool'
  }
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
  if(c.kind==='file_edit'&&c.reportedChanges)return L('Ответ инструмента · ','Tool response · ')+facts['В ответе']
  if(c.kind==='file_edit'&&facts['Для записи'])return L('Запись · ','Write · ')+trText(facts['Для записи'])
  if(c.kind==='file_edit')return facts['В запросе']?L('Патч · ','Patch · ')+trText(facts['В запросе']):L('Запрос на изменение файла','File edit request')
  return trText(c.sub.split(' · ').filter(t=>!['есть вывод по порядку','есть результат','вызов в журнале','пустой результат','ошибка'].includes(t)).join(' · '))
}
function reviewLines(lines,plain=false){
  return lines.map((line,i)=>{
    const sign=plain?'':line[0]
    const change=sign==='+'?'added':sign==='-'?'removed':line.startsWith('@@')&&!plain?'hunk':''
    const marker=plain?i+1:change==='added'?'+':change==='removed'?'−':''
    const text=plain||!['+','-',' '].includes(sign)?line:line.slice(1)
    return `<span class="review-line ${change}"><i>${marker}</i><span>${esc(text||' ')}</span></span>`
  }).join('')
}

function eventReview(c){
  if(c.steps?.length)return `<ol class="plan-list">${c.steps.map(s=>`<li>${ic(s.status==='completed'?'circle-check':s.status==='in_progress'?'clock':'circle-dashed',15)}<span>${esc(s.title)}</span></li>`).join('')}</ol>`
  const writing=typeof c.writePreview==='string'&&!c.diff
  if(!writing&&!c.diff&&!c.gitDiff){
    if(c.kind!=='file_edit')return ''
    const stats=c.reportedChanges
    const note=c.sourceClipped?L('Журнал обрезан. Полное сравнение недоступно.','Log truncated. Full comparison unavailable.'):L('В журнале нет данных для сравнения.','No comparable text in the log.')
    return `<section class="review"><div class="review-result"><span>${L('Ответ инструмента','Tool response')}</span>${stats?`<b>+${esc(stats[0])}</b><em>−${esc(stats[1])}</em>`:''}</div><small>${note}</small></section>`
  }
  const proposal=c.gitDiff?L('Разница по Git','Git diff'):
    !c.ok?L('Неудачная попытка','Failed attempt'):
    writing&&c.createdFile?L('Файл создан','File created'):
    writing?L('Содержимое для записи','Requested content'):L('Предложенные изменения','Proposed changes')
  const files=[]
  const add=(name,action)=>files.push({name,action,lines:[]})
  const labels={Update:L('Правка','Edit'),Add:L('Создание','Add'),Delete:L('Удаление','Delete')}
  const lines=(writing?c.writePreview:c.gitDiff||c.diff).split(/\r?\n/)
  const patch=!writing&&!c.gitDiff&&lines[0].trim()==='*** Begin Patch'
  let inHunk=false
  for(const line of lines){
    const header=patch&&line.match(/^\*\*\* (Update|Delete|Add) File: (.+)/)
    if(header){add(header[2],labels[header[1]]);continue}
    if(patch&&line.startsWith('*** Move to: ')&&files.length){files.at(-1).name+=' → '+line.slice(13);continue}
    if(patch&&line.startsWith('*** '))continue
    if(c.gitDiff&&line.startsWith('diff --git ')){add(line.slice(11).split(' b/').at(-1),'Git');inHunk=false;continue}
    if(c.gitDiff&&!inHunk&&/^(index |--- |\+\+\+ )/.test(line))continue
    if(line.startsWith('@@'))inHunk=true
    if(!files.length)add(c.filePath||c.name,writing?L('Запись','Write'):labels.Update)
    files.at(-1).lines.push(line)
  }
  return `<section class="review"><strong>${proposal}</strong>${files.map((f,i)=>{
    const count=sign=>f.lines.filter(l=>l.startsWith(sign)).length
    const stats=writing?`<small>${f.lines.length} ${L('стр.','lines')}</small>`:f.lines.length?`<b>+${count('+')}</b><em>−${count('-')}</em>`:''
    return `<details ${i===0&&f.lines.length?'open':''}><summary><small>${f.action}</small><span title="${esc(f.name)}">${esc(displayPath(f.name))}</span>${stats}</summary>${f.lines.length?`<pre>${reviewLines(f.lines,writing)}</pre>`:''}</details>`
  }).join('')}${c.previewClipped||c.sourceClipped?`<small>${L('Показана часть записи. Счётчики относятся к видимым строкам.','Partial preview. Counts cover visible lines.')}</small>`:''}</section>`
}

function eventDetails(c,id){
  const facts={}
  for(const [k,v] of Object.entries(c.facts||{}))facts[isEn()?(FACT_KEY_EN[k]||k):k]=isEn()?trText(v):v
  const desc=isEn()?(c.descriptionEn||c.description):c.description
  if(desc)facts[L('Назначение','Purpose')]=desc
  if(c.filePath)facts[L('Файл','File')]=c.filePath
  if(c.returnedSkills?.length)facts[L('Текст навыка','Skill text')]=c.returnedSkills.join(', ')
  if(c.toolOrigin)facts[L('Инструмент агента','Agent tool')]=[c.tool,sourceTitle(c.toolOrigin),scopeTitle(c.toolOrigin)].filter(Boolean).join(' · ')
  if(c.provider)facts[L('Происхождение','Origin')]=sourceTitle(c)
  if(c.appliesTo)facts[L('Область действия','Scope')]=[scopeTitle(c),c.projectSubpath].filter(Boolean).join(' · ')
  if(c.plugin)facts[L('Плагин','Plugin')]=c.plugin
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
  const diff=eventReview(c)
  if(c.reportedChanges&&!c.diff)delete facts[isEn()?(FACT_KEY_EN['В ответе']||'В ответе'):'В ответе']
  if(c.diff||c.gitDiff||typeof c.writePreview==='string'){
    for(const key of ['Файлы патча','В запросе'])delete facts[isEn()?(FACT_KEY_EN[key]||key):key]
    delete facts[L('Файл','File')]
  }
  const command=facts[L('Команда','Command')]
  if(command)delete facts[L('Команда','Command')]
  return `<div class="evidence" id="detail-${id}">
    ${command?`<pre class="command-preview">${esc(command)}</pre>`:''}
    ${diff}
    <dl>${Object.entries(facts).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
    <div class="evidence-actions">
      <button data-raw="${id}" aria-expanded="${raw}">${ic('braces',14)} ${label} ${ic(raw?'chevron-up':'chevron-down',13)}</button>
      ${c.fileKey?`<button data-open-file="${id}">${ic('file-search',14)} ${L('Файл на диске','File on disk')} ${ic('arrow-up-right',13)}</button>`:''}
    </div>
    ${raw?`<pre class="journal">${esc(c.detail||L('Нет текста в журнале','No log text'))}</pre>`:''}
  </div>`
}
const GROUP_ORDER=['errors','skill','rule','hook','mcp','tool','system','file_read','file_edit','cmd','search','plan','agent','compact','other']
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
      ${msgs.some(m=>m.calls?.length)?`<button class="btn-soft" data-fold-all="${allFolded?'0':'1'}">${ic(allFolded?'chevrons-up-down':'chevrons-down-up',13)} ${allFolded?L('Развернуть все','Expand all'):L('Свернуть все','Collapse all')}</button>`:''}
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
  return search+renderSessionBanner()+renderContextHero()+feedHtml
}

function isConfiguredItem(x){
  return Boolean(x&&!x.logOnly&&x.kind!=='tool'&&x.scope!=='В журнале модели')
}
function connectedData(){
  return [
    ['rules',L('Правила','Rules')],
    ['mcp','MCP'],
    ['plugins',L('Плагины','Plugins')],
    ['skills',L('Навыки','Skills')],
    ['hooks',L('Хуки','Hooks')]
  ]
}
function inventoryGroupTitle(cat,title,id){
  const noun=cat==='mcp'?L('MCP-серверы','MCP servers'):title
  if(cat==='rules')return {
    global:L('Глобальные правила','Global rules'),project:L('Правила проекта','Project rules'),
    local:L('Личные правила проекта','Personal project rules'),session:L('Правила сессии','Session rules'),
    unknown:L('Правила с неизвестной областью действия','Rules of unknown scope')
  }[id]
  if(id==='unknown')return noun+L(' без установленного источника',' of unknown origin')
  return sourceName(id)+' '+(cat==='mcp'?noun:noun.toLowerCase())
}
function renderConnectedResults(){
  const q=invQuery.trim().toLowerCase()
  const sections=[]
  for(const [origKey,title] of connectedData()){
    if(invCat!=='all'&&invCat!==origKey)continue
    const arr=rep.inv[origKey]||[]
    const rules=origKey==='rules'
    const group=rules?scopeOf:sourceOf
    for(const id of Object.keys(rules?scopes:sources)){
      if(id==='mixed')continue
      const heading=inventoryGroupTitle(origKey,title,id)
      const items=arr.filter(x=>isConfiguredItem(x)&&group(x)===id&&matchesAxes(x,invSource,invScope)&&
        (!q||[heading,x.name,x.desc,x.descEn,x.scope,trText(x.scope),sourceTitle(x),scopeTitle(x),sourceDetail(x),x.path,x.plugin,...(x.tools||[])].join(' ').toLowerCase().includes(q)))
      items.sort((a,b)=>scopeOf(a).localeCompare(scopeOf(b))||(a.projectSubpath||'').localeCompare(b.projectSubpath||''))
      if(!items.length)continue
      const key=origKey+'-'+id
      const open=!collapsedInventory.has(key)
      sections.push(`<section class="cat-sec">
        <button class="cat-head" data-group="${key}" aria-expanded="${open}">
          ${sourceHeader(id,heading,items.length)}${ic(open?'chevron-up':'chevron-down',14)}
        </button>
        ${open?`<div class="cat-grid">${items.map(x=>{
        const idx=arr.indexOf(x)
        const canToggle=!embedded&&app==='Codex'&&scopeOf(x)==='global'&&((x.kind==='plugin'&&x.tomlKey)||(x.kind==='mcp'&&x.config&&!x.plugin&&sourceOf(x)==='external'))
        const on=x.state!=='off'
        const meta=[]
        const detail=sourceDetail(x)
        if(detail)meta.push(esc(detail))
        if(x.kind==='plugin'&&x.parts){
          if(x.parts.skills)meta.push(L('навыков ','skills ')+x.parts.skills)
          if(x.parts.mcp)meta.push('MCP '+x.parts.mcp)
          if(x.parts.rules)meta.push(L('правил ','rules ')+x.parts.rules)
          if(x.parts.hooks)meta.push(L('хуков ','hooks ')+x.parts.hooks)
        }
        if(x.tokens)meta.push(`≈${shortTok(x.tokens)} ${L('ток.','tok.')}`)
        if(x.state==='empty')meta.push(L('Пустой файл · добавить инструкции','Empty file · add instructions'))
        if(x.state==='partial')meta.push(L('частично по лимиту','truncated by limit'))
        if(x.state==='limit')meta.push(L('за лимитом','over limit'))
        if(x.state==='broken')meta.push(L('файл недоступен','file missing'))
        if(x.state==='manual')meta.push(x.kind==='rule'?L('прочитано отдельно','read separately'):L('вручную','manual'))
        if(x.recent>0)meta.push(L(`за ${rep.scanned} чат.: ${x.recent}`,`last ${rep.scanned} chats: ${x.recent}`))
        if(x.state==='unverified')meta.push(L('Подключение не подтверждено','Connection unverified'))
        if(!on)meta.push(`<span class="off-tag">${L('выключен','disabled')}</span>`)
        return `<div class="cat-item" role="button" tabindex="0" data-inv="${origKey}:${idx}">
          ${renderTile(x,'cat-logo',20)}
          <div class="cat-body">
            <div class="cat-name"><span>${esc(x.name)}</span>${axisLabel(x,rules)}</div>
            <div class="cat-desc">${esc(x.kind==='rule'&&x.path?displayPath(x.path):isEn()?(x.descEn||x.desc):x.desc)}</div>
            ${meta.length?`<div class="cat-meta">${meta.join(' · ')}</div>`:''}
          </div>
          <div class="cat-act">
            ${canToggle?`<button class="switch-btn ${on?'':'off'}" data-tog-kind="${esc(x.kind)}" data-tog-target="${esc(x.tomlKey||x.name)}" data-tog-next="${on?'0':'1'}">${on?L('Вкл','On'):L('Выкл','Off')}</button>`:
              `<span style="color:var(--muted)">${ic(x.manageable||x.pluginRule&&x.provider==='external'?'pencil':'chevron-right',16)}</span>`}
          </div>
        </div>`
      }).join('')}</div>`:''}
      </section>`)
    }
  }
  if(sections.length)return sections.join('')
  const filtered=invCat!=='all'||q||invSource!=='all'||invScope!=='all'
  const empty=filtered?L('Нет совпадений по выбранным фильтрам.','No matches for current filters.'):
    L('Подключённые компоненты не найдены.','No connected components found.')
  return `<div class="empty">${empty}${filtered?`<br><button data-clear-inv class="inventory-link">${L('Сбросить фильтры','Clear filters')}</button>`:''}</div>`
}

function renderConnected(){
  const cats=connectedData()
  function filter(id,label,choices,current){
    return `<label class="axis-filter ${current==='all'?'':'filtered'}">
      <span>${label}</span>
      <select id="${id}" aria-label="${label}">
        <option value="all">${L('Все','All')}</option>
        ${Object.entries(choices).filter(([key])=>key!=='mixed').map(([key,[,ru,en]])=>
          `<option value="${key}" ${key===current?'selected':''}>${L(ru,en)}</option>`).join('')}
      </select>
    </label>`
  }
  const controls=[['all',L('Все','All')],...cats]
  const scopeNote=rep.cwd?L('Профиль и открытый проект','Profile & open project'):L('Настройки профиля','App profile settings')
  const scopeHint=L('Всё, что подключено и настроено в приложении в целом, включая выключенные компоненты.','Everything configured in the app overall, including disabled components.')
  return `<div class="inventory-controls">
    <div class="ctx-head-bar">
      <div class="row" style="gap:6px">
        ${ic(APP_ICON[app],14)}
        <span class="ctx-tab-title">${L('Подключено','Connected')} · ${esc(app)}</span>
      </div>
      <span class="cut inv-scope-note" title="${esc(scopeHint)}">${scopeNote}</span>
    </div>
    <div class="row">
      <label class="search-pill grow">${ic('search',16)}<input id="invSearch" type="search" aria-label="${L('Поиск','Search')}" placeholder="${L('Имя или путь','Name or path')} · Ctrl+K" value="${esc(invQuery)}"></label>
      <button class="filter-toggle icon-btn" data-filters="inv" aria-expanded="${invFilters}" title="${L('Фильтры','Filters')}" aria-label="${L('Фильтры','Filters')}">${ic('sliders-horizontal',16)}${[invSource,invScope].filter(x=>x!=='all').length||''}</button>
    </div>
    <div class="axis-filters" ${invFilters?'':'hidden'}>
      ${filter('invSource',L('Источник','Origin'),sources,invSource)}
      ${filter('invScope',L('Область','Scope'),scopes,invScope)}
    </div>
    <div class="chips">${controls.map(([id,l])=>`<button class="chip ${invCat===id?'active':''}" aria-pressed="${invCat===id}" data-icat="${id}">${l}</button>`).join('')}</div>
  </div>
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
  const source=o.source
  const from=source&&source.provider&&source.kind!=='catalog'&&!(source.kind==='schema'&&source.evidence==='disk')?
    `<div class="source-line">
      <span>${L('Источник','Origin')} <b>${esc(sourceTitle(source))}</b></span>
      <span>${L('Область','Scope')} <b>${esc(scopeTitle(source))}</b></span>
      ${esc(sourceDetail(source))}
    </div>`:''
  if(o.type==='file'){
    const f=editState
    const hasCall=Boolean(o.callDetail)
    const mode=o.mode||'file'
    return `<div class="drawer">
      <div class="drawer-bar">
        <button class="btn-soft" data-close-ov="1">${ic('arrow-left',14)} ${L('Назад','Back')}</button>
        <b class="grow cut" style="font-size:14.5px">${esc(trText(f.title))}</b>
        ${!embedded&&f.path?`<button class="btn-soft" data-reveal="${esc(f.path)}">${ic('folder-open',13)} ${L('Папка','Folder')}</button>`:''}
        ${f.path?`<button class="icon-btn" data-copy="${esc(f.path)}" title="${L('Копировать путь','Copy path')}">${ic('copy',14)}</button>`:''}
      </div>
      ${from}
      ${hasCall?`<div class="seg" style="align-self:flex-start">
        <button class="seg-btn ${mode==='file'?'active':''}" data-ov-mode="file">${L('Файл на диске','File on disk')}</button>
        <button class="seg-btn ${mode==='call'?'active':''}" data-ov-mode="call">${L('Запись журнала','Log entry')} (≈${num(o.tokens)} ${L('ток.','tok.')})</button>
      </div>`:''}
      ${mode==='call'?`<pre class="codebox">${esc(o.callDetail)}</pre>`:`
        <div class="drawer-path">${esc(f.path)}</div>
        <textarea id="fileArea" class="codebox" spellcheck="false" ${f.editing?'':'readonly'}></textarea>
        <div class="row" style="justify-content:space-between;flex-wrap:wrap">
          ${f.editable&&source?.plugin&&source?.kind==='rule'?`<span class="plugin-warning">${L('Обновление плагина может перезаписать правки.','Plugin updates may overwrite your changes.')}</span>`:''}
          <span style="font-size:12px;color:var(--sub)">${f.editable?(f.editing?L('Ctrl+S · Просмотр изменений','Ctrl+S · Review changes'):L('Файл доступен для редактирования','Editable file')):L('Только чтение (управляется самим приложением)','Read-only (managed by the host app)')}</span>
          ${f.editable?`<div class="row file-actions" style="gap:6px">${f.manageable&&!f.editing?`<button class="danger" data-delete>${L('Удалить','Delete')}</button>`:''}${f.editing?`<button id="cancelEditBtn" class="btn-soft">${L('Отмена','Cancel')}</button>`:''}<button id="editBtn" class="btn-primary">${f.editing?L('Проверить и сохранить','Review & save'):L('Изменить файл','Edit file')}</button></div>`:''}
        </div>
      `}
    </div>`
  }
  return `<div class="drawer">
    <div class="drawer-bar">
      <button class="btn-soft" data-close-ov="1">${ic('arrow-left',14)} ${L('Назад','Back')}</button>
      <b class="grow cut" style="font-size:14.5px">${esc(trText(o.title))}</b>
      ${!embedded&&o.path?`<button class="btn-soft" data-reveal="${esc(o.path)}">${ic('folder-open',13)} ${L('Папка','Folder')}</button>`:''}
      <button class="btn-soft" data-copy-ov="1">${ic('copy',13)} ${L('Копировать','Copy')}</button>
    </div>
    ${from}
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
  if(!preserveScroll)box.scrollTop=0
  const ae=preserveScroll?document.activeElement:null
  const activeId=ae?.id||null
  const selStart=ae&&'selectionStart' in ae?ae.selectionStart:null
  const selEnd=ae&&'selectionEnd' in ae?ae.selectionEnd:null
  const selDir=ae&&'selectionDirection' in ae?ae.selectionDirection:undefined

  if(overlay){
    box.innerHTML=renderOverlay()
    if(overlay.type==='file'&&(overlay.mode||'file')==='file'){
      const ta=$('#fileArea');ta.value=editState.current
      ta.onkeydown=e=>{
        if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
          e.preventDefault()
          if(dirty&&!ta.readOnly)saveEditedFile()
        }
      }
      ta.oninput=()=>{editState.current=ta.value;dirty=ta.value!==editState.original;host(dirty?'dirty':'clean');if($('#editBtn'))$('#editBtn').disabled=editState.editing&&!dirty}
      if(editState.editing){ta.focus();if($('#editBtn'))$('#editBtn').disabled=!dirty}
      if($('#editBtn'))$('#editBtn').onclick=saveEditedFile
      if($('#cancelEditBtn'))$('#cancelEditBtn').onclick=()=>{if(editState.scope)return closeOverlay();editState.current=editState.original;editState.editing=false;dirty=false;host('clean');draw()}
    }
    return
  }

  box.innerHTML=tab==='chat'?renderChat():tab==='context'?renderContext():tab==='connected'?renderConnected():renderSessions()
  const field=$('#feedFind')
  if(field)field.oninput=()=>{findText=field.value;hitIndex=0;findStep(0)}
  const cs=$('#ctxSearch')
  if(cs){
    cs.oninput=()=>{ctxQuery=cs.value;ctxCollapsedOverrides.clear();$('#ctxResults').innerHTML=renderContextResults();box.scrollTop=0}
    for(const id of ['ctxSource','ctxScope'])$('#'+id).onchange=e=>{
      if(id==='ctxSource')ctxSource=e.target.value
      else ctxScope=e.target.value
      ctxCollapsedOverrides.clear();draw();$('#'+id).focus()
    }
  }
  const is=$('#invSearch')
  if(is){
    is.oninput=()=>{invQuery=is.value;collapsedInventory.clear();$('#invResults').innerHTML=renderConnectedResults();box.scrollTop=0}
    for(const id of ['invSource','invScope'])$('#'+id).onchange=e=>{
      if(id==='invSource')invSource=e.target.value
      else invScope=e.target.value
      collapsedInventory.clear();draw();$('#'+id).focus()
    }
  }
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

async function addInstruction(){
  const targets=rep.ruleTargets
  const prompt=askDialog({title:L('Добавить инструкцию','Add instruction'),
    note:L('Выберите область действия. В существующий файл можно дописать правило.','Choose a scope. Existing files open for appending.'),
    okText:L('Продолжить','Continue')})
  $('#dlgBody').innerHTML=targets.map((t,i)=>`<label class="target-row">
    <input type="radio" name="scope" value="${i}" ${i?'':'checked'}>
    <span><b>${t.scope==='global'?L('Все проекты','All projects'):L('Этот проект','This project')}</b>
      · ${t.exists?L('Дополнить','Append'):L('Создать','Create')}<small>${esc(t.path)}</small></span></label>`).join('')
  if(!await prompt)return
  const target=targets[+$('#dlgBody input:checked').value]
  returnTop=$('#main').scrollTop
  const name=target.path.split(/[\\/]/).pop()
  if(target.exists){
    const rule=rep.inv.rules.find(r=>r.path?.toLowerCase()===target.path.toLowerCase()&&r.manageable)
    if(!rule?.key)throw Error(L('Файл недоступен. Обновите список.','File unavailable. Refresh the list.'))
    await openFileOverlay(rule.key,name,{source:rule})
    if(!editState?.editable)return
    editState.editing=true
    draw()
    const area=$('#fileArea')
    area.setSelectionRange(area.value.length,area.value.length)
    area.scrollTop=area.scrollHeight
  }else{
    editState={title:name,path:target.path,scope:target.scope,editable:true,original:'',current:'',editing:true}
    overlay={type:'file',source:{kind:'rule',provider:'user',appliesTo:target.scope}}
    draw()
  }
}

async function changeFiles(op,data){
  if(writing)return
  writing=true
  ++serial;deferredSnap=null
  try{
    const result=await api(op,{...data,id:rep.id})
    if(op==='delete')lastDeleted={...result,id:rep.id,name:editState.title}
    if(op==='restore')lastDeleted=null
    dirty=false;host('clean')
    overlay=editState=null;tab='context'
    if(op==='create'){ctxCat='rules';ctxQuery='';ctxSource=ctxScope='all';ctxMode='session'}
    try{rep=await api('inspect',{app,id:rep.id,follow:false})}finally{draw()}
    toast(op==='delete'?L('Удалено. Копия сохранена в Pure.','Deleted. Pure kept a backup.'):
      L('Сохранено на диске. Агент увидит изменения при следующем чтении.','Saved. Changes apply when the agent reads the file again.'))
  }finally{writing=false}
}

async function deleteInstruction(){
  const f=editState
  if(!f?.manageable||f.editing)return
  const note=L('Удаляется только этот файл. Pure сохранит копию для восстановления.','Only this file will be deleted. Pure will keep a recoverable copy.')
  if(await askDialog({title:L('Удалить файл?','Delete file?'),note:f.path+'\n'+note,okText:L('Удалить','Delete')}))
    await changeFiles('delete',{key:f.key,version:f.version})
}

async function restoreInstruction(){
  if(lastDeleted?.id===rep.id)await changeFiles('restore',{key:lastDeleted.undo})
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
  editState={key,title,manageable:[...rep.inv.rules,...rep.inv.skills].some(x=>x.key===key&&x.manageable),path:data.path,version:data.version,editable:data.editable,original:normText,current:normText,editing:false}
  overlay={type:'file',mode:'file',...extra}
  draw()
}

async function saveEditedFile(){
  const f=editState
  if(!f||writing)return
  if(!f.editing){f.editing=true;draw();return}
  if(f.scope){
    if(!f.current.trim())return toast(L('Введите текст инструкции','Enter an instruction'))
    if(await askDialog({title:L('Создать файл?','Create file?'),note:f.path,diff:f.current,okText:L('Создать','Create')}))
      await changeFiles('create',{scope:f.scope,text:f.current})
    return
  }
  const a=f.original.split('\n'),z=f.current.split('\n')
  let i=0;while(i<a.length&&i<z.length&&a[i]===z[i])i++
  while(a.length>i&&z.length>i&&a.at(-1)===z.at(-1)){a.pop();z.pop()}
  const diff=[...a.slice(i).map(x=>'-'+x),...z.slice(i).map(x=>'+'+x)].join('\n')
  const ok=await askDialog({title:L('Сохранить изменения на диск?','Save changes to disk?'),note:L(`${f.path} (строка ${i+1}). Будет создана резервная копия.`,`${f.path} (line ${i+1}). A backup will be created.`),diff,review:true,okText:L('Сохранить','Save')})
  if(!ok)return
  const btn=$('#editBtn');if(btn)btn.disabled=true
  const n=++serial;deferredSnap=null
  try{
    writing=true
    $('#fileArea').readOnly=true
    const res=await api('save',{key:f.key,version:f.version,text:f.current})
    if(n!==serial)return
    f.version=res.version;f.original=f.current;f.editing=false;dirty=false;host('clean')
    toast(L('Сохранено. Изменения вступят в силу при следующем чтении файла.','Saved. Changes apply when the file is next read.'))
    try{
      const fresh=await api('inspect',{id:rep.id,app,follow:false})
      if(n===serial)rep=fresh
    }catch{}
  }finally{
    writing=false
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
    const item=e.target.matches('.cat-item[data-inv],.cat-item[data-inst]')&&e.target
    if(item){e.preventDefault();item.click()}
  }
})

$('#main').addEventListener('click',async e=>{
  const t=e.target
  if(writing)return
  const filter=t.closest('[data-filters]')
  if(filter){
    if(filter.dataset.filters==='ctx')ctxFilters=!ctxFilters
    else invFilters=!invFilters
    draw();$('#main [data-filters]')?.focus();return
  }
  if(t.closest('[data-new-rule]'))return addInstruction()
  if(t.closest('[data-delete]'))return deleteInstruction()
  if(t.closest('[data-undo]'))return restoreInstruction()
  const cmode=t.closest('[data-cmode]')
  if(cmode){
    ctxMode=cmode.dataset.cmode;ctxCollapsedOverrides.clear()
    draw()
    if(!e.detail)$(`[data-cmode="${ctxMode}"]`)?.focus()
    return
  }
  if(t.closest('[data-clear-inv]')){
    invCat=invSource=invScope='all';invQuery='';collapsedInventory.clear();draw();return
  }
  if(t.closest('[data-clear-ctx]')){
    ctxCat=ctxSource=ctxScope='all';ctxQuery='';ctxCollapsedOverrides.clear();draw();return
  }
  if(t.closest('[data-open-ctx]')){
    tab='context';draw();return
  }
  const ccatBtn=t.closest('[data-ccat]')
  if(ccatBtn){
    ctxCat=ccatBtn.dataset.ccat;ctxCollapsedOverrides.clear();draw()
    if(!e.detail)$(`[data-ccat="${ctxCat}"]`)?.focus()
    return
  }
  const ctxGroup=t.closest('[data-ctx-group]')
  if(ctxGroup){
    const key=ctxGroup.dataset.ctxGroup
    const isOpen=ctxGroup.getAttribute('aria-expanded')==='true'
    ctxCollapsedOverrides.set(key,isOpen)
    $('#ctxResults').innerHTML=renderContextResults()
    $(`[data-ctx-group="${key}"]`)?.focus({preventScroll:true})
    return
  }
  const group=t.closest('[data-group]')
  if(group){
    const key=group.dataset.group
    collapsedInventory.has(key)?collapsedInventory.delete(key):collapsedInventory.add(key)
    $('#invResults').innerHTML=renderConnectedResults()
    $(`[data-group="${key}"]`)?.focus({preventScroll:true})
    return
  }
  if(t.closest('[data-endfind]')){findOpen=false;draw(true);return}
  if(t.closest('[data-step]')){findStep(+t.closest('[data-step]').dataset.step);return}
  const jump=t.closest('[data-jump]')
  if(jump){showHit(jump.dataset.jump);return}
  if(t.closest('[data-retry]')){refresh(true);return}
  if(t.closest('[data-jump-sess]')){tab='sessions';draw();return}
  if(t.closest('[data-act="limit"]')){await askLimit();return}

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
    returnTop=$('#main').scrollTop
    if(x.fileKey)await openFileOverlay(x.fileKey,x.name,x.evidence==='log'?{callDetail:x.text,tokens:x.tokens,source:x}:{source:x})
    else{overlay={type:'text',title:x.name,source:x,sub:`${trText(x.sub)} · ≈${num(x.tokens)} ${L('токенов','tokens')}`,text:x.text||L('Нет содержимого','No content'),path:x.filePath};draw()}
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
    if(callBtn.dataset.openFile){returnTop=$('#main').scrollTop;await openFileOverlay(c.fileKey,c.name,{callDetail:c.detail,tokens:c.tokens,source:c});return}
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
    returnTop=$('#main').scrollTop
    if(!x.key&&x.logOnly&&x.instructionIndex!=null){
      const entry=rep.instructions[x.instructionIndex]
      overlay={type:'text',title:x.name,source:x,text:entry.text,sub:entry.sub};draw();return
    }
    const schemaEntry=rep.instructions?.[x.schemaIndex??x.instructionIndex]
    if(x.key)await openFileOverlay(x.key,x.name,schemaEntry?{source:x,callDetail:schemaEntry.text,tokens:schemaEntry.tokens}:{source:x})
    else if(schemaEntry){
      overlay={type:'text',title:x.name,source:x,sub:`${trText(schemaEntry.sub)} · ≈${num(schemaEntry.tokens)} ${L('токенов','tokens')}`,text:schemaEntry.text,path:x.path};draw()
    }else{
      const desc=isEn()?(x.descEn||x.desc):x.desc
      const info=[x.kind==='rule'&&x.recordedPath?L('Файл недоступен. Путь сохранён в журнале.','File unavailable. Path recorded in log.'):desc,x.recordedPath,x.tools?.length?L('Инструменты:\n• ','Tools:\n• ')+x.tools.join('\n• '):'',x.path?L('Путь: ','Path: ')+x.path:''].filter(Boolean).join('\n\n')
      overlay={type:'text',title:x.name,source:x,text:info,path:x.path};draw()
    }
    return
  }

  const icatBtn=t.closest('[data-icat]')
  if(icatBtn){
    invCat=icatBtn.dataset.icat;collapsedInventory.clear()
    draw()
    if(!e.detail)$(`[data-icat="${invCat}"]`).focus()
    return
  }

  const pickBtn=t.closest('[data-pick-sess]')
  if(pickBtn){await inspectSession(pickBtn.dataset.pickSess);return}

  const modeBtn=t.closest('[data-ov-mode]')
  if(modeBtn&&overlay){if(dirty){toast(L('Сохраните или отмените правки','Save or discard changes first'));return}overlay.mode=modeBtn.dataset.ovMode;draw();return}

  const revBtn=t.closest('[data-reveal]')
  if(revBtn){await api('reveal',{path:revBtn.dataset.reveal});return}

  const cpBtn=t.closest('[data-copy]')
  if(cpBtn){host('copy:'+cpBtn.dataset.copy);toast(L('Скопировано','Copied'));return}

  if(t.closest('[data-copy-ov]')){host('copy:'+(overlay?.text||''));toast(L('Скопировано','Copied'));return}
  if(t.closest('[data-close-ov]'))await closeOverlay()
})

async function closeOverlay(){
  if(!await guardDirty())return
  overlay=null;editState=null;draw();$('#main').scrollTop=returnTop
}

document.addEventListener('keydown',async e=>{
  if($('#dlg').open)return
  if(e.ctrlKey&&e.code==='KeyF'&&!overlay){
    e.preventDefault()
    if(tab==='chat'){findOpen=true;draw(true);$('#feedFind')?.select()}
    else ($('#ctxSearch')||$('#invSearch')||$('#sessSearch'))?.focus()
    return
  }
  if(e.key==='Enter'&&e.target.id==='feedFind'){e.preventDefault();findStep(e.shiftKey?-1:1);return}
  if(e.key==='Escape'&&!overlay&&findOpen){findOpen=false;draw(true);return}
  if(e.key==='Escape'&&overlay){e.preventDefault();await closeOverlay()}
  else if(e.key==='F5'||(e.ctrlKey&&e.code==='KeyR')){e.preventDefault();refresh(true)}
  else if(e.ctrlKey&&e.code==='KeyK'){
    e.preventDefault()
    if(overlay)return
    if(tab==='chat'||tab==='context'){tab='connected';draw()}
    ($('#invSearch')||$('#sessSearch'))?.focus()
  }
})

async function switchApp(nextApp){
  if(embedded)return
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  const data=await api('inspect',{app:nextApp,follow:true})
  if(n!==serial)return
  followSession=true
  pinnedId=''
  if(pendingApp===nextApp)pendingApp=''
  app=data.app||nextApp;rep=data;overlay=null;editState=null;invCat=invSource=invScope='all';invQuery=''
  ctxMode='session';ctxCat=ctxSource=ctxScope='all';ctxQuery='';ctxCollapsedOverrides.clear()
  collapsedInventory.clear();clearMsgState();draw()
}

async function inspectSession(id){
  if(embedded&&!sessions.some(s=>s.id===id))return
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  const data=await api('inspect',{id,app,follow:false})
  if(n!==serial)return
  followSession=false
  pinnedId=id
  pendingApp=''
  rep=data;app=rep.app;tab='chat';overlay=null;editState=null;ctxMode='session';ctxCat=ctxSource=ctxScope='all';ctxQuery='';ctxCollapsedOverrides.clear();clearMsgState();draw()
}

async function refresh(manual=false){
  if(!await guardDirty())return
  const n=++serial;deferredSnap=null
  try{
    document.body.classList.add('loading')
    warmed=''
    const lst=await api('list')
    if(n!==serial)return
    if(lst.icons&&!Object.keys(ICONS).length){ICONS=lst.icons;setupChromeIcons()}
    if((!embedded||!rep)&&(lst.lang==='ru'||lst.lang==='en'))lang=lst.lang
    applyChromeLang()
    sessions=lst.sessions;running=lst.running;loadErr=''
    if(lst.error&&manual)toast(lst.error)
    let nextApp=app
    if(!rep){
      const live=['Antigravity','Codex','Claude Code'].find(a=>running[a])
      nextApp=(followApp&&APP_ICON[lastDockRaw]?lastDockRaw:live)||(sessions[0]?.app)||'Codex'
    }
    const keepId=followSession?(rep?.id||''):pinnedId
    if(followSession&&followApp&&APP_ICON[lastDockRaw])nextApp=lastDockRaw
    if(!rep&&APP_ICON[window.purePreferredApp])nextApp=window.purePreferredApp
    const data=await api('inspect',{id:embedded||nextApp===app?keepId:'',app:nextApp,follow:followSession})
    if(n!==serial)return
    if(data.id!==rep?.id)clearMsgState()
    if(embedded&&!data.id&&!rep)tab='sessions'
    overlay=null;editState=null;rep=data;app=rep.app;draw()
    if(followSession&&followApp&&APP_ICON[lastDockRaw]&&app!==lastDockRaw&&!window.purePreferredApp)await switchApp(lastDockRaw)
    if(manual)toast(L('Обновлено','Refreshed'))
  }catch(e){
    if(n!==serial)return
    loadErr=L('Не удалось загрузить данные: ','Failed to load data: ')+(e?.message||String(e))
    draw();toast(loadErr)
  }finally{document.body.classList.remove('loading')}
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
if(!embedded)setInterval(warm,1200)
let rebind=null
window.pureRebind=apply=>{
  rebind=apply
  window.pureSync()
}
window.pureSync=()=>syncPanel().catch(e=>toast(e.message))
document.addEventListener('visibilitychange',()=>{if(!document.hidden)window.pureSync()})
async function syncPanel(){
  if(writing)return
  if(rebind&&!dirty&&!$('#dlg').open){
    rebind();rebind=null
    embeddedThread=window.pureThreadId
    pinnedId=embeddedThread;followSession=true
    rep=overlay=editState=null;clearMsgState();draw()
    return refresh()
  }
  if(hostHidden||document.hidden||(tab==='chat'&&findOpen)||pointerDown||dirty||overlay||$('#dlg').open||Object.keys(pending).length||!rep)return
  if(followSession&&followApp&&pendingApp&&pendingApp!==app)return switchApp(pendingApp)
  const cur=serial,curApp=app
  const x=await api('poll',{id:followSession?rep.id:pinnedId,app:curApp,follow:followSession,overview:true,full:tab==='sessions',hash:rep.hash||''})
  if(cur!==serial||curApp!==app||dirty||overlay||$('#dlg').open||(tab==='chat'&&findOpen))return
  const sessChanged=sessSig(sessions)!==sessSig(x.sessions)
  sessions=x.sessions;running=x.running
  if(sessChanged)warmed=''
  if(x.snapshot){
    if(pointerDown){deferredSnap={snap:x.snapshot,serial:cur,app:curApp};return}
    const changed=x.snapshot.id!==rep.id
    if(changed){
      clearMsgState()
      if(!rep.id&&x.snapshot.id&&tab==='sessions'&&!sessQuery)tab='chat'
    }
    rep=x.snapshot;draw(!changed)
  }else if(sessChanged&&tab==='sessions'&&!pointerDown){
    const r=$('#sessResults');if(r)r.innerHTML=renderSessionResults()
    renderHeader()
  }else{
    renderHeader()
  }
}
setInterval(window.pureSync,embedded?2500:6000)

refresh()
