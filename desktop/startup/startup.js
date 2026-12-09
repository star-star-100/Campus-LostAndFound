const screens = Object.fromEntries(['cover', 'login', 'register'].map(id => [id, document.getElementById(id)]))
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)')
const openButton = document.getElementById('open')
const coverMessage = document.getElementById('cover-message')
const loginForm = screens.login.querySelector('form')
const registerForm = screens.register.querySelector('form')
const avatarFile = document.getElementById('avatar-file')
const avatarPreview = document.getElementById('avatar-preview')
const avatarLabel = document.getElementById('avatar-label')
let current = 'cover'
let switching = false
let avatar = null
let avatarUrl = null
let avatarChange = 0
let coverMessageTimer

async function goTo(next) {
  if (switching || next === current) return
  switching = true
  const update = () => {
    screens[current].hidden = true
    current = next
    screens[current].hidden = false
    window.startup.setCoverAppearance(next === 'cover')
  }
  if (document.startViewTransition && document.visibilityState === 'visible' && !reducedMotion.matches) {
    const transition = document.startViewTransition(update)
    transition.ready.catch(() => {})
    await transition.updateCallbackDone
  } else {
    update()
  }
  switching = false
  const target = next === 'cover' ? openButton : screens[next].querySelector('input[name="username"]')
  target.focus({ preventScroll: true })
}

function showMessage(element, message = '') {
  element.textContent = message
  element.hidden = !message
}

function showCoverMessage(message = '', duration = 0) {
  clearTimeout(coverMessageTimer)
  coverMessage.classList.toggle('is-success', duration > 0)
  showMessage(coverMessage, message)
  if (duration > 0) coverMessageTimer = setTimeout(showCoverMessage, duration)
}

function setBusy(screen, busy) {
  screen.setAttribute('aria-busy', String(busy))
  for (const control of screen.querySelectorAll('button, input')) control.disabled = busy
}

async function enterWorkspace() {
  document.body.classList.add('leaving')
  const fade = document.querySelector('main').getAnimations()[0]
  if (fade) await fade.finished
  const result = await window.startup.showWorkspace()
  if (result?.error) throw new Error(result.error)
}

openButton.addEventListener('click', async () => {
  if (switching) return
  showCoverMessage()
  setBusy(screens.cover, true)
  try {
    const result = await window.startup.checkSession()
    if (result.error) throw new Error(result.error)
    if (result.authenticated) await enterWorkspace()
    else await goTo('login')
  } catch (error) {
    document.body.classList.remove('leaving')
    showCoverMessage(error.message)
  } finally {
    setBusy(screens.cover, false)
    if (current === 'cover' && !document.body.classList.contains('leaving')) openButton.focus({ preventScroll: true })
  }
})

document.getElementById('register-link').addEventListener('click', () => {
  showMessage(loginForm.querySelector('.form-error'))
  goTo('register')
})

for (const button of document.querySelectorAll('[data-back]')) {
  button.addEventListener('click', () => {
    const screen = screens[current]
    resetForm(screen.querySelector('form'))
    if (current === 'register') {
      avatarChange++
      setAvatar(null)
      registerForm.querySelector('[type="submit"]').disabled = false
    }
    goTo(button.dataset.back)
  })
}

function setPasswordVisible(button, visible) {
  document.getElementById(button.getAttribute('aria-controls')).type = visible ? 'text' : 'password'
  button.textContent = visible ? '隐藏' : '显示'
  button.setAttribute('aria-label', visible ? '隐藏密码' : '显示密码')
}

for (const button of document.querySelectorAll('.password-toggle')) {
  button.addEventListener('click', () => setPasswordVisible(button, button.textContent === '显示'))
}

function resetForm(form) {
  form.reset()
  showMessage(form.querySelector('.form-error'))
  setPasswordVisible(form.querySelector('.password-toggle'), false)
}

function setAvatar(blob) {
  avatar = blob
  if (avatarUrl) URL.revokeObjectURL(avatarUrl)
  avatarUrl = blob ? URL.createObjectURL(blob) : null
  if (avatarUrl) avatarPreview.src = avatarUrl
  else avatarPreview.removeAttribute('src')
  avatarPreview.hidden = !avatarUrl
  avatarLabel.textContent = blob ? '更换头像' : '上传头像（选填）'
}

document.getElementById('pick-avatar').addEventListener('click', () => avatarFile.click())
avatarFile.addEventListener('change', async () => {
  const [file] = avatarFile.files
  avatarFile.value = ''
  if (!file) return
  const request = ++avatarChange
  const error = registerForm.querySelector('.form-error')
  const submit = registerForm.querySelector('[type="submit"]')
  showMessage(error)
  submit.disabled = true
  try {
    if (file.size > 10 * 1024 * 1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      throw new Error('请选择 10 MB 以内的 JPG、PNG 或 WebP 图片')
    }
    const source = await createImageBitmap(file)
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = 256
    const context = canvas.getContext('2d', { alpha: false })
    const size = Math.min(source.width, source.height)
    context.fillStyle = '#f5faff'
    context.fillRect(0, 0, 256, 256)
    context.imageSmoothingQuality = 'high'
    context.drawImage(source, (source.width - size) / 2, (source.height - size) / 2, size, size, 0, 0, 256, 256)
    source.close()
    const photo = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .88))
    if (!photo) throw new Error('无法读取这张图片，请换一张试试')
    if (request === avatarChange && current === 'register') setAvatar(photo)
  } catch (failure) {
    if (request === avatarChange && current === 'register') {
      showMessage(error, failure.name === 'Error' ? failure.message : '无法读取这张图片，请换一张试试')
    }
  } finally {
    if (request === avatarChange) submit.disabled = false
  }
})

for (const form of [loginForm, registerForm]) {
  const error = form.querySelector('.form-error')
  form.addEventListener('input', event => {
    if (event.target !== avatarFile) showMessage(error)
  })
  form.addEventListener('submit', async event => {
    event.preventDefault()
    if (switching || form.querySelector('[type="submit"]').disabled) return
    const registering = form === registerForm
    const username = form.elements.username.value.trim().toLowerCase()
    const password = form.elements.password.value
    if (!/^[a-z0-9_]{3,32}$/.test(username)) {
      showMessage(error, '账号请输入 3–32 位字母、数字或下划线')
      form.elements.username.focus()
      return
    }
    if (password.length < 8 || password.length > 128) {
      showMessage(error, '请输入 8–128 个字符的密码')
      form.elements.password.focus()
      return
    }

    const screen = screens[current]
    showMessage(error)
    setBusy(screen, true)
    try {
      if (registering) {
        const result = await window.startup.register({ username, password, avatar: await avatar?.arrayBuffer() })
        if (result.error) throw new Error(result.error)
        resetForm(registerForm)
        resetForm(loginForm)
        avatarChange++
        setAvatar(null)
        await goTo('cover')
        if (result.warning) showCoverMessage(result.warning)
        else showCoverMessage('注册成功', 1500)
      } else {
        const result = await window.startup.login({ username, password })
        if (result.error) throw new Error(result.error)
        await enterWorkspace()
      }
    } catch (failure) {
      document.body.classList.remove('leaving')
      showMessage(error, failure.message)
    } finally {
      setBusy(screen, false)
    }
  })
}
