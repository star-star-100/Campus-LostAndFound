'use strict'

const path = require('node:path')
const { app, BrowserWindow, Menu, ipcMain, shell } = require('electron')

const DEV_SERVER_URL = 'http://127.0.0.1:5173'
const ALLOWED_EXTERNAL_PROTOCOLS = new Set(['https:', 'mailto:'])

let mainWindow = null

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 1024,
    minHeight: 680,
    show: false,
    backgroundColor: '#f5f7fa',
    title: '校园失物招领',
    icon: path.join(__dirname, '../resources/icon.ico'),
    webPreferences: {
      preload: path.join(__dirname, '../preload/index.js'),
      // 安全基线：渲染进程拿不到 Node，只能通过 preload 暴露的固定通道
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      webSecurity: true,
      spellcheck: false
    }
  })

  mainWindow.once('ready-to-show', () => mainWindow.show())
  mainWindow.on('closed', () => {
    mainWindow = null
  })

  // 限制站内导航：只允许开发服务器与打包后的 file:// 页面
  mainWindow.webContents.on('will-navigate', (event, url) => {
    const isDev = url.startsWith(DEV_SERVER_URL)
    const isFile = url.startsWith('file://')
    if (!isDev && !isFile) {
      event.preventDefault()
      safeOpenExternal(url)
    }
  })

  // 禁止新开窗口，一律交给系统浏览器
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    safeOpenExternal(url)
    return { action: 'deny' }
  })

  // 禁止渲染进程加载任意外部来源的 webview/preload
  mainWindow.webContents.on('will-attach-webview', (event) => event.preventDefault())

  // 三种加载路径：
  //   --dev          → Vite 开发服务器（支持 HMR）
  //   已打包         → 安装包内的 resources/frontend/index.html
  //   未打包且非 dev → 本地 frontend/dist（用于验证构建产物）
  const devMode = !app.isPackaged && process.argv.includes('--dev')

  if (devMode) {
    mainWindow.loadURL(DEV_SERVER_URL)
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else if (app.isPackaged) {
    mainWindow.loadFile(path.join(process.resourcesPath, 'frontend', 'index.html'))
  } else {
    mainWindow.loadFile(path.join(__dirname, '..', '..', 'frontend', 'dist', 'index.html'))
  }
}

function safeOpenExternal(rawUrl) {
  try {
    const url = new URL(rawUrl)
    if (ALLOWED_EXTERNAL_PROTOCOLS.has(url.protocol)) {
      shell.openExternal(url.href)
    }
  } catch {
    // 非法 URL 直接忽略
  }
}

/** 只有主窗口发来的 IPC 才处理，避免任意 frame 调用 */
function fromMainWindow(event) {
  return mainWindow && event.sender === mainWindow.webContents
}

ipcMain.handle('app:info', (event) => {
  if (!fromMainWindow(event)) return null
  return {
    name: app.getName(),
    version: app.getVersion(),
    electron: process.versions.electron,
    chrome: process.versions.chrome,
    platform: process.platform,
    packaged: app.isPackaged
  }
})

ipcMain.handle('shell:open-external', (event, url) => {
  if (!fromMainWindow(event) || typeof url !== 'string') return false
  safeOpenExternal(url)
  return true
})

function buildMenu() {
  if (app.isPackaged) {
    Menu.setApplicationMenu(null)
    return
  }
  Menu.setApplicationMenu(
    Menu.buildFromTemplate([
      {
        label: '开发',
        submenu: [
          { role: 'reload' },
          { role: 'forceReload' },
          { role: 'toggleDevTools' },
          { type: 'separator' },
          { role: 'quit' }
        ]
      }
    ])
  )
}

const gotTheLock = app.requestSingleInstanceLock()
if (!gotTheLock) {
  app.quit()
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore()
      mainWindow.focus()
    }
  })

  app.whenReady().then(() => {
    buildMenu()
    createWindow()

    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow()
    })
  })

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit()
  })
}
