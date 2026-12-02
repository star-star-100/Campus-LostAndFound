const { app, BrowserWindow, dialog, Menu } = require('electron')
const { randomBytes } = require('node:crypto')
const { spawn } = require('node:child_process')
const { createWriteStream, mkdirSync } = require('node:fs')
const path = require('node:path')
const readline = require('node:readline')
const { setTimeout: delay } = require('node:timers/promises')

const development = !app.isPackaged && process.argv.includes('--dev')
const profile = path.resolve(process.env.CAMPUS_DATA_DIR || path.join(app.getPath('appData'), 'CampusLostAndFound'))
mkdirSync(profile, { recursive: true })
app.setPath('userData', profile)
app.setAppUserModelId('com.campus.lostandfound')

let win
let splash
let child
let quitting = false

const title = '拾回 · 校园失物招领'
const icon = path.join(__dirname, 'resources', 'icon.ico')

function lockWindow(window) {
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  window.webContents.on('will-navigate', event => event.preventDefault())
  window.webContents.on('will-attach-webview', event => event.preventDefault())
}

async function showSplash() {
  splash = new BrowserWindow({
    title, icon, width: 478, height: 332, center: true, frame: false, resizable: false,
    fullscreenable: false, show: false, backgroundColor: '#222b34',
    webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true, partition: 'campus-startup' },
  })
  lockWindow(splash)
  splash.on('closed', () => {
    splash = null
    if (!quitting && (!win || win.isDestroyed() || !win.isVisible())) app.quit()
  })
  await splash.loadFile(path.join(__dirname, 'startup', 'index.html'))
  splash.show()
  await delay(1250)
}

function startService(key) {
  const service = app.isPackaged
    ? path.join(process.resourcesPath, 'service', 'campus-service.exe')
    : path.join(__dirname, '..', 'backend', 'dist', 'campus-service', 'campus-service.exe')
  const frontend = app.isPackaged
    ? path.join(process.resourcesPath, 'frontend')
    : path.join(__dirname, '..', 'frontend', 'dist')
  const log = createWriteStream(path.join(profile, 'service.log'), { flags: 'w' })
  log.on('error', error => console.error(error.message))
  child = spawn(service, [], {
    env: { ...process.env, CAMPUS_DATA_DIR: profile, CAMPUS_DESKTOP_KEY: key, CAMPUS_FRONTEND_DIR: frontend,
      CAMPUS_SECURE_COOKIE: '0', PYTHONUTF8: '1' },
    windowsHide: true,
  })
  child.stdin.on('error', () => {})
  child.stderr.pipe(log)
  const lines = readline.createInterface({ input: child.stdout })
  return new Promise((resolve, reject) => {
    let started = false
    const timeout = setTimeout(() => reject(new Error('等待本地服务启动超时。')), 30000)
    lines.on('line', line => {
      const match = /^CAMPUS_READY (\d+)$/.exec(line)
      if (match && !started) {
        started = true
        clearTimeout(timeout)
        resolve(`http://127.0.0.1:${match[1]}`)
      }
    })
    child.once('error', () => {
      clearTimeout(timeout)
      reject(new Error('无法启动本地服务。'))
    })
    child.once('exit', () => {
      clearTimeout(timeout)
      if (!started) reject(new Error('本地服务启动失败。请检查数据库配置和日志。'))
      else if (!quitting) {
        dialog.showErrorBox('本地服务已停止', '请重新打开应用后再试。')
        app.quit()
      }
    })
  })
}

async function createWindow(origin, key) {
  win = new BrowserWindow({
    title, icon,
    width: 1390, height: 910, minWidth: 420, minHeight: 530,
    show: false, backgroundColor: '#f8f8f6',
    webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true },
  })
  lockWindow(win)
  const session = win.webContents.session
  session.setPermissionRequestHandler((contents, permission, callback) => callback(false))
  session.setPermissionCheckHandler(() => false)
  if (key) {
    const webContentsId = win.webContents.id
    session.webRequest.onBeforeRequest({ urls: ['<all_urls>'] }, (details, callback) => {
      callback({ cancel: new URL(details.url).origin !== origin })
    })
    session.webRequest.onBeforeSendHeaders({ urls: [origin + '/*'] }, (details, callback) => {
      if (details.webContentsId !== webContentsId) {
        callback({ cancel: true })
        return
      }
      callback({ requestHeaders: { ...details.requestHeaders, 'X-Campus-Desktop': key } })
    })
  }
  await win.loadURL(origin + '/')
}

if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => {
    const active = splash || win
    if (!active || active.isDestroyed()) return
    if (active.isMinimized()) active.restore()
    active.focus()
  })
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null)
    const key = development ? '' : randomBytes(32).toString('hex')
    try {
      const origin = development ? Promise.resolve('http://127.0.0.1:5173') : startService(key)
      await Promise.all([showSplash(), origin.then(address => createWindow(address, key))])
      if (quitting) return
      win.show()
      splash?.close()
    } catch (error) {
      if (quitting) return
      dialog.showErrorBox('拾回启动失败', `${error.message}\n\n服务日志：${path.join(profile, 'service.log')}`)
      app.quit()
    }
  })
}

app.on('before-quit', () => {
  quitting = true
  if (child && child.exitCode === null) child.stdin.end()
})
app.on('window-all-closed', () => app.quit())
