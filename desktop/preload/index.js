'use strict'

const { contextBridge, ipcRenderer } = require('electron')

/**
 * 渲染进程唯一可见的桌面能力入口。
 * 只暴露固定方法，不透出 ipcRenderer 本身。
 */
contextBridge.exposeInMainWorld('desktop', {
  isDesktop: true,
  platform: process.platform,

  /** @returns {Promise<{name:string,version:string,electron:string,chrome:string,platform:string,packaged:boolean}|null>} */
  getAppInfo: () => ipcRenderer.invoke('app:info'),

  /** 仅在主进程允许的协议白名单内打开外部链接 */
  openExternal: (url) => ipcRenderer.invoke('shell:open-external', String(url))
})
