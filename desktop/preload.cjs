const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('campusDesktop', {
  newNotification() { ipcRenderer.send('campus:notice') },
})

let accountAvatar
let avatarUrl
let placedOn

function placeAvatar() {
  const button = document.querySelector('.account-button')
  const target = button?.querySelector('.avatar')
  const label = button?.querySelector('.account-label strong')
  const show = avatarUrl && target && label?.textContent === accountAvatar.name
  if (placedOn && (!show || placedOn !== target)) {
    placedOn.style.removeProperty('background-image')
    placedOn.style.removeProperty('background-position')
    placedOn.style.removeProperty('background-size')
    placedOn.style.removeProperty('color')
    placedOn = null
  }
  if (show) {
    target.style.backgroundImage = 'url("' + avatarUrl + '")'
    target.style.backgroundPosition = 'center'
    target.style.backgroundSize = 'cover'
    target.style.color = 'transparent'
    placedOn = target
  }
}

ipcRenderer.on('campus:avatar', (_event, avatar) => {
  if (avatarUrl) URL.revokeObjectURL(avatarUrl)
  accountAvatar = avatar
  avatarUrl = avatar ? URL.createObjectURL(new Blob([
    Uint8Array.from(atob(avatar.photo), character => character.charCodeAt(0)),
  ], { type: 'image/jpeg' })) : null
  placeAvatar()
})

window.addEventListener('DOMContentLoaded', () => {
  const observer = new MutationObserver(placeAvatar)
  observer.observe(document.body, { childList: true, characterData: true, subtree: true })
  placeAvatar()
}, { once: true })
