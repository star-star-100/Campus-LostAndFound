const { app, BrowserWindow, dialog, ipcMain, Menu, Notification, session: electronSession, Tray } = require('electron')
const { randomBytes } = require('node:crypto')
const { spawn } = require('node:child_process')
const { createWriteStream, mkdirSync, readFileSync } = require('node:fs')
const path = require('node:path')
const readline = require('node:readline')
const { pathToFileURL } = require('node:url')
const { cookieName, requestAccount, readCredentials, readUpload, saveAvatar, readAccountAvatar } = require('./desktop-auth.cjs')

const development = !app.isPackaged && process.argv.includes('--dev')
const appId = 'com.campus.lostandfound'
const profile = path.resolve(process.env.CAMPUS_DATA_DIR || path.join(app.getPath('appData'), 'CampusLostAndFound'))
mkdirSync(profile, { recursive: true })
app.setPath('userData', profile)
app.setAppUserModelId(appId)

let win
let splash
let child
let quitting = false
let tray
let keepInTray = false
let activeOrigin
let latestDesktopNotice = 0
let connection
let startupBusy = false

const title = '拾物'
const icon = path.join(__dirname, 'resources', 'icon.ico')
app.setName(title)
const startupFile = path.join(__dirname, 'startup', 'index.html')
const startupUrl = pathToFileURL(startupFile).href
const startupControls = cover => ({
  color: '#00000000',
  symbolColor: cover ? '#ffffff' : '#36566a',
  height: 42,
})

function desktopConfig() {
  const file = path.join(profile, 'desktop.json')
  let config
  try {
    config = JSON.parse(readFileSync(file, 'utf8'))
  } catch (error) {
    if (error.code === 'ENOENT') return {}
    throw new Error('桌面连接配置 desktop.json 格式错误。')
  }
  if (!config || typeof config !== 'object' || Array.isArray(config)) throw new Error('桌面连接配置必须是 JSON 对象。')
  if (config.server == null) return { tray: config.tray === true }
  try {
    const server = new URL(config.server)
    if (server.protocol !== 'https:' || server.username || server.password || server.search || server.hash || server.pathname !== '/') {
      throw new Error()
    }
    return { server: server.origin, tray: config.tray === true }
  } catch {
    throw new Error('desktop.json 的 server 必须是学校 HTTPS 服务的根地址。')
  }
}

function showMainWindow() {
  if (!win || win.isDestroyed()) return
  if (win.isMinimized()) win.restore()
  win.show()
  win.focus()
}

function createTray() {
  tray = new Tray(icon)
  tray.setToolTip(title)
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: '打开拾物', click: showMainWindow },
    { label: '退出', click: () => app.quit() },
  ]))
  tray.on('click', showMainWindow)
}

ipcMain.on('campus:notice', event => {
  if (!win || event.sender.id !== win.webContents.id || event.senderFrame !== win.webContents.mainFrame ||
      !event.senderFrame.url || new URL(event.senderFrame.url).origin !== activeOrigin ||
      !Notification.isSupported() || win.isFocused() || Date.now() - latestDesktopNotice < 12000) return
  latestDesktopNotice = Date.now()
  const notice = new Notification({ title, body: '收到新的校园失物招领消息。' })
  notice.on('click', showMainWindow)
  notice.show()
})

function lockWindow(window) {
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }))
  window.webContents.on('will-navigate', event => event.preventDefault())
  window.webContents.on('will-attach-webview', event => event.preventDefault())
}

function setTaskbarDetails(window) {
  if (process.platform !== 'win32' || !app.isPackaged) return
  window.setAppDetails({
    appId,
    // Explorer resolves this path itself, so the taskbar icon lives outside app.asar.
    appIconPath: path.join(process.resourcesPath, 'app-icon.ico'),
    appIconIndex: 0,
    relaunchCommand: `"${process.execPath}"`,
    relaunchDisplayName: title,
  })
}

async function showSplash() {
  splash = new BrowserWindow({
    title, icon, width: 1040, height: 700, minWidth: 420, minHeight: 530, center: true,
    show: false, backgroundColor: '#28799f',
    ...(process.platform === 'win32' && { titleBarStyle: 'hidden', titleBarOverlay: startupControls(true) }),
    webPreferences: {
      nodeIntegration: false, contextIsolation: true, sandbox: true, partition: 'campus-startup',
      preload: path.join(__dirname, 'startup', 'preload.cjs'),
    },
  })
  setTaskbarDetails(splash)
  lockWindow(splash)
  splash.on('closed', () => {
    splash = null
    if (!quitting && (!win || win.isDestroyed() || !win.isVisible())) app.quit()
  })
  await splash.loadFile(startupFile)
  splash.show()
}

function fromStartup(event) {
  return splash && event.sender === splash.webContents && event.senderFrame === splash.webContents.mainFrame
    && event.senderFrame.url === startupUrl
}

ipcMain.on('campus:startup-appearance', (event, cover) => {
  if (fromStartup(event) && process.platform === 'win32') splash.setTitleBarOverlay(startupControls(cover === true))
})

ipcMain.handle('campus:startup', async (event, action, payload) => {
  if (!fromStartup(event) || startupBusy) return { error: '请稍后重试' }
  startupBusy = true
  try {
    const { origin, key, scope } = await connection
    switch (action) {
      case 'session': {
        const account = await requestAccount(origin, key, 'me')
        if (account) await prepareWorkspace(origin, key, scope, account)
        return { authenticated: Boolean(account) }
      }
      case 'login': {
        const account = await requestAccount(origin, key, 'login', readCredentials(payload))
        await prepareWorkspace(origin, key, scope, account)
        return { authenticated: true }
      }
      case 'register': {
        const credentials = readCredentials(payload)
        const avatar = readUpload(payload.avatar)
        const account = await requestAccount(origin, key, 'register', { ...credentials, name: credentials.username })
        if (avatar) {
          try {
            await saveAvatar(profile, scope, account, avatar)
          } catch (error) {
            console.error('Could not save avatar:', error.code)
            return { warning: '注册成功，头像保存失败。点击登录进入' }
          }
        }
        return {}
      }
      case 'show-workspace': {
        if (!win || win.isDestroyed()) throw new Error('暂时无法打开失物大厅，请重新尝试')
        if (keepInTray && !tray) createTray()
        showMainWindow()
        splash.close()
        return {}
      }
      default: return { error: '暂时无法完成操作，请重新尝试' }
    }
  } catch (error) {
    return { error: error.message }
  } finally {
    startupBusy = false
  }
})

function startService(key) {
  const service = app.isPackaged
    ? path.join(process.resourcesPath, 'service', 'campus-service.exe')
    : path.join(__dirname, '..', 'backend', 'dist', 'campus-service', 'campus-service.exe')
  const frontend = app.isPackaged
    ? path.join(process.resourcesPath, 'frontend')
    : path.join(__dirname, 'renderer')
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
  // A configured school site may still be serving an older frontend without a drag region.
  const customTitleBar = process.platform === 'win32' && (Boolean(key) || development)
  win = new BrowserWindow({
    title, icon,
    width: 1390, height: 910, minWidth: 420, minHeight: 530,
    show: false, backgroundColor: '#fcfdff',
    ...(customTitleBar && {
      titleBarStyle: 'hidden',
      titleBarOverlay: { color: '#f7fafd', symbolColor: '#36506a', height: 42 },
    }),
    webPreferences: { nodeIntegration: false, contextIsolation: true, sandbox: true,
      preload: path.join(__dirname, 'preload.cjs') },
  })
  setTaskbarDetails(win)
  win.on('page-title-updated', event => event.preventDefault())
  win.on('close', event => {
    if (!quitting && keepInTray) {
      event.preventDefault()
      win.hide()
    }
  })
  activeOrigin = origin
  lockWindow(win)
  const session = win.webContents.session
  session.setPermissionRequestHandler((contents, permission, callback) => callback(false))
  session.setPermissionCheckHandler(() => false)
  if (!development) {
    const webContentsId = win.webContents.id
    const socketOrigin = origin.replace(/^http/, 'ws')
    session.webRequest.onBeforeRequest({ urls: ['<all_urls>'] }, (details, callback) => {
      const requestOrigin = new URL(details.url).origin
      callback({ cancel: requestOrigin !== origin && requestOrigin !== socketOrigin })
    })
    if (key) session.webRequest.onBeforeSendHeaders({ urls: [origin + '/*', socketOrigin + '/*'] }, (details, callback) => {
      if (details.webContentsId == null || details.webContentsId === -1) {
        callback({})
        return
      }
      if (details.webContentsId !== webContentsId) {
        callback({ cancel: true })
        return
      }
      callback({ requestHeaders: { ...details.requestHeaders, 'X-Campus-Desktop': key } })
    })
  }
  await win.loadURL(origin + '/')
}

async function prepareWorkspace(origin, key, scope, account) {
  if (!account) throw new Error('登录信息已失效，请重新登录')
  if (win && !win.isDestroyed()) return
  try {
    await createWindow(origin, key)
  } catch {
    win?.destroy()
    win = null
    throw new Error('暂时无法打开失物大厅，请重新尝试')
  }
  const workspace = win
  const cookies = electronSession.defaultSession.cookies
  const host = new URL(origin).hostname
  let revision = 0
  async function showAvatar(user) {
    const generation = ++revision
    const avatar = await readAccountAvatar(profile, scope, user)
    if (generation === revision && !workspace.isDestroyed()) workspace.webContents.send('campus:avatar', avatar)
  }
  async function refreshAvatar() {
    const generation = ++revision
    try {
      const user = await requestAccount(origin, key, 'me')
      if (generation === revision && !workspace.isDestroyed()) await showAvatar(user)
    } catch {
      if (generation === revision && !workspace.isDestroyed()) await showAvatar(null)
    }
  }
  function sessionChanged(_event, cookie, cause, removed) {
    const domain = cookie.domain.replace(/^\./, '')
    if (cookie.name !== cookieName || (domain !== host && !host.endsWith('.' + domain))) return
    if (!removed) refreshAvatar()
    else if (cause !== 'overwrite') showAvatar(null)
  }
  cookies.on('changed', sessionChanged)
  electronSession.defaultSession.webRequest.onCompleted({ urls: [origin + '/api/users/me'] }, details => {
    if (details.webContentsId === workspace.webContents.id && details.method === 'PATCH' && details.statusCode === 200) {
      refreshAvatar()
    }
  })
  workspace.webContents.on('did-finish-load', refreshAvatar)
  workspace.once('closed', () => {
    cookies.off('changed', sessionChanged)
    electronSession.defaultSession.webRequest.onCompleted(null)
  })
  await showAvatar(account)
}

if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (!splash) {
      showMainWindow()
      return
    }
    const active = splash
    if (!active || active.isDestroyed()) return
    if (active.isMinimized()) active.restore()
    active.focus()
  })
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null)
    try {
      const config = desktopConfig()
      keepInTray = Boolean(config.tray)
      const key = development || config.server ? '' : randomBytes(32).toString('hex')
      const origin = development ? Promise.resolve('http://127.0.0.1:5173')
        : config.server ? Promise.resolve(config.server) : startService(key)
      connection = origin.then(address => ({ origin: address, key, scope: config.server || 'local' }))
      await Promise.all([showSplash(), connection])
    } catch (error) {
      if (quitting) return
      dialog.showErrorBox('拾物启动失败', `${error.message}\n\n服务日志：${path.join(profile, 'service.log')}`)
      app.quit()
    }
  })
}

app.on('before-quit', () => {
  quitting = true
  if (child && child.exitCode === null) child.stdin.end()
})
app.on('window-all-closed', () => app.quit())
