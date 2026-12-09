const { net, session } = require('electron')
const { createHash, randomUUID } = require('node:crypto')
const { mkdir, readFile, rename, unlink, writeFile } = require('node:fs/promises')
const path = require('node:path')

const cookieName = 'campus_session'
const maxAvatarBytes = 128 * 1024

async function storeSession(cookies, origin, headers) {
  const tokenHeader = headers.find(value => value.startsWith(cookieName + '='))
  if (!tokenHeader) return
  const [pair, ...attributes] = tokenHeader.split(';')
  const token = pair.slice(cookieName.length + 1)
  const age = attributes.map(value => value.trim()).find(value => /^max-age=/i.test(value))
  const seconds = age ? Number(age.split('=')[1]) : 0
  if (!/^[A-Za-z0-9_-]+$/.test(token) || !Number.isFinite(seconds) || seconds <= 0) return
  await cookies.set({
    url: origin + '/',
    name: cookieName,
    value: token,
    path: '/',
    httpOnly: true,
    sameSite: 'strict',
    secure: origin.startsWith('https:'),
    expirationDate: Date.now() / 1000 + seconds,
  })
  await cookies.flushStore()
}

async function requestAccount(origin, key, action, body) {
  const browserSession = session.defaultSession
  const cookies = browserSession.cookies
  const [cookie] = await cookies.get({ url: origin + '/', name: cookieName })
  return new Promise((resolve, reject) => {
    const request = net.request({
      url: new URL('/api/auth/' + action, origin).href,
      method: body ? 'POST' : 'GET',
      session: browserSession,
      credentials: 'omit',
      redirect: 'error',
    })
    if (key) request.setHeader('X-Campus-Desktop', key)
    if (cookie) request.setHeader('Cookie', cookieName + '=' + cookie.value)
    if (body) request.setHeader('Content-Type', 'application/json')

    const failed = () => {
      clearTimeout(timeout)
      reject(new Error('暂时无法连接服务，请重新尝试'))
    }
    const timeout = setTimeout(() => {
      failed()
      request.abort()
    }, 12000)
    request.on('error', failed)
    request.on('response', response => {
      const chunks = []
      response.on('data', chunk => chunks.push(chunk))
      response.on('error', failed)
      response.on('end', () => {
        clearTimeout(timeout)
        let result
        try {
          result = JSON.parse(Buffer.concat(chunks).toString('utf8'))
        } catch {
          reject(new Error('服务未返回登录信息，请重新尝试'))
          return
        }
        if (response.statusCode >= 200 && response.statusCode < 300) {
          const headers = response.headers['set-cookie'] || []
          storeSession(cookies, origin, Array.isArray(headers) ? headers : [headers])
            .then(() => resolve(result), () => reject(new Error('暂时无法保存登录状态，请重新尝试')))
        } else if (typeof result?.detail === 'string') {
          reject(new Error(result.detail))
        } else {
          reject(new Error('暂时无法验证账号，请重新尝试'))
        }
      })
    })
    request.end(body ? JSON.stringify(body) : undefined)
  })
}

function readCredentials(payload) {
  const { username, password } = payload || {}
  if (typeof username !== 'string' || !/^[a-z0-9_]{3,32}$/.test(username)
      || typeof password !== 'string' || password.length < 8 || password.length > 128) {
    throw new Error('请检查账号和密码的格式')
  }
  return { username, password }
}

function readUpload(value) {
  if (value == null) return null
  if (!(value instanceof ArrayBuffer) || value.byteLength < 4 || value.byteLength > maxAvatarBytes) {
    throw new Error('无法保存这张头像，请换一张试试')
  }
  const image = Buffer.from(value)
  if (image[0] !== 0xff || image[1] !== 0xd8 || image[image.length - 2] !== 0xff || image[image.length - 1] !== 0xd9) {
    throw new Error('无法保存这张头像，请换一张试试')
  }
  return image
}

function avatarPath(profile, scope, account) {
  const id = createHash('sha256').update(JSON.stringify([scope, account.id, account.username])).digest('hex')
  return path.join(profile, 'avatars', id + '.jpg')
}

async function saveAvatar(profile, scope, account, photo) {
  const target = avatarPath(profile, scope, account)
  const temporary = target + '.' + randomUUID()
  await mkdir(path.dirname(target), { recursive: true })
  try {
    await writeFile(temporary, photo, { flag: 'wx' })
    await rename(temporary, target)
  } finally {
    await unlink(temporary).catch(() => {})
  }
}

async function readAccountAvatar(profile, scope, account) {
  if (!account) return null
  const photo = await readFile(avatarPath(profile, scope, account)).catch(() => null)
  if (!photo || photo.length > maxAvatarBytes) return null
  return { name: account.name, photo: photo.toString('base64') }
}

module.exports = { cookieName, requestAccount, readCredentials, readUpload, saveAvatar, readAccountAvatar }
