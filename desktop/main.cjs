const { app, BrowserWindow, dialog, Menu } = require('electron')
const { randomBytes } = require('node:crypto')
const { spawn } = require('node:child_process')
const { createWriteStream, mkdirSync } = require('node:fs')
const path = require('node:path')
const readline = require('node:readline')

const development = !app.isPackaged && process.argv.includes('--dev')
const profile = path.resolve(process.env.CAMPUS_DATA_DIR || path.join(app.getPath('appData'), 'CampusLostAndFound'))
mkdirSync(profile, { recursive: true })
app.setPath('userData', profile)
app.setAppUserModelId('com.campus.lostandfound')

let win
let child
let quitting = false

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
    title: '拾回 · 校园失物招领',
    width: 1390, height: 910, minWidth: 420, minHeight: 530,
    show: false, backgroundColor: '#f5f7f3',
    icon: path.join(__dirname, 'resources', 'icon.ico'),
    webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true },
  })
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  win.webContents.on('will-navigate', event => event.preventDefault())
  win.webContents.on('will-attach-webview', event => event.preventDefault())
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
  win.show()
}

if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (!win || win.isDestroyed()) return
    if (win.isMinimized()) win.restore()
    win.focus()
  })
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null)
    const key = development ? '' : randomBytes(32).toString('hex')
    try {
      const origin = development ? 'http://127.0.0.1:5173' : await startService(key)
      await createWindow(origin, key)
    } catch (error) {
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
