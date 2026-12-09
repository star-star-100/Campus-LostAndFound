const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('startup', {
  checkSession: () => ipcRenderer.invoke('campus:startup', 'session'),
  login: credentials => ipcRenderer.invoke('campus:startup', 'login', credentials),
  register: credentials => ipcRenderer.invoke('campus:startup', 'register', credentials),
  showWorkspace: () => ipcRenderer.invoke('campus:startup', 'show-workspace'),
  setCoverAppearance: cover => ipcRenderer.send('campus:startup-appearance', cover),
})
