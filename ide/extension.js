const vscode = require('vscode')
const fs = require('node:fs')
const path = require('node:path')
const { spawn } = require('node:child_process')
const { createInterface } = require('node:readline')
const { randomBytes } = require('node:crypto')

function documentFor(root) {
  const load = name => fs.readFileSync(path.join(root,'ui',name),'utf8')
  const nonce = randomBytes(18).toString('base64')
  const styles = load('styles.css') + `
    body{border:none;border-radius:0}
    .win-acts,.grip,#resizeGrip,#theme{display:none!important}
    header,.nav-bar{cursor:default}
    .nav-bar{flex-wrap:wrap;gap:4px;padding:4px}
    #navSeg{max-width:100%;overflow-x:auto}
    #navSeg .seg-btn{padding:5px;font-size:12px}
    #navSeg .ic{display:none}
  `
  const bridge = `
    const pureBridge = (() => {
      const api = acquireVsCodeApi()
      return { postMessage: value => api.postMessage(value),
               addEventListener: (type, cb) => window.addEventListener(type,cb) }
    })()
    window.purePreferredApp = ${/antigravity/i.test(vscode.env.appName) ? "'Antigravity'" : "'Codex'"}
    window.pureHostDark = () => document.body.classList.contains('vscode-dark') ||
      document.body.classList.contains('vscode-high-contrast')
  `
  const theme = `
    function syncHostTheme(){
      document.documentElement.dataset.theme = window.pureHostDark() ? 'dark' : 'light'
    }
    new MutationObserver(syncHostTheme).observe(document.body,{attributes:true,attributeFilter:['class']})
    syncHostTheme()
  `
  return load('index.html')
    .replace("script-src 'unsafe-inline'", "script-src 'nonce-"+nonce+"'")
    .replace('<script>', '<script nonce="'+nonce+'">')
    .replace('{{HOTKEY}}','')
    .replace('{{style}}',()=>styles)
    .replace('{{script}}',()=>bridge + load('app.js').replaceAll('chrome.webview','pureBridge') + theme)
}

exports.activate = context => {
  const root = context.extensionPath
  const badge = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 30)
  badge.text = '$(book) Pure'
  badge.command = 'pure.activity'
  badge.tooltip = 'Pure · Open inspector'
  badge.show()
  let current
  context.subscriptions.push(badge,vscode.commands.registerCommand('pure.activity',async()=>{
    await vscode.commands.executeCommand('pure.inspector.focus')
  }))
  const provider = {
    resolveWebviewView(view) {
      const web = view.webview
      current = web
      web.options = {enableScripts:true,localResourceRoots:[]}
      const proc = spawn('python',['-I','-B','-u','-X','utf8','core.py'],
        {cwd:root,windowsHide:true,stdio:['pipe','pipe','ignore']})
      let stopped = false
      const fail = () => {
        if(stopped)return
        stopped = true
        web.postMessage({backendExited:true})
        vscode.window.showErrorMessage('Pure: check Python 3.11+ in PATH and reopen the panel.')
      }
      proc.on('error',fail)
      proc.on('exit',fail)
      proc.stdin.on('error',fail)
      const lines = createInterface({input:proc.stdout})
      lines.on('line',line=>{
        try {
          const reply = JSON.parse(line)
          const result = reply.result
          const ctx = result?.ctx || result?.snapshot?.ctx
          if(ctx)badge.text = '$(book) Pure' + (ctx.pct==null?'':' '+(ctx.guess?'≈':'')+ctx.pct+'%')
          web.postMessage(reply)
        } catch { fail() }
      })
      const subscription = web.onDidReceiveMessage(msg=>{
        if(typeof msg==='string'){
          if(msg.startsWith('copy:'))vscode.env.clipboard.writeText(msg.slice(5))
          return
        }
        if(!msg || !Number.isInteger(msg.seq))return
        if(stopped)web.postMessage({seq:msg.seq,error:'Pure backend unavailable'})
        else proc.stdin.write(JSON.stringify(msg)+'\n')
      })
      const cleanup = new vscode.Disposable(()=>{
        if(current===web){current=undefined;badge.text='$(book) Pure'}
        stopped=true
        subscription.dispose()
        lines.close()
        proc.kill()
      })
      view.onDidDispose(()=>cleanup.dispose())
      context.subscriptions.push(cleanup)
      web.html=documentFor(root)
    }
  }
  context.subscriptions.push(vscode.window.registerWebviewViewProvider('pure.inspector',provider,
    {webviewOptions:{retainContextWhenHidden:true}}))
}
