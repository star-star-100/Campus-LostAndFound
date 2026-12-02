export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.status = status
  }
}

export async function api(path, { body, ...options } = {}) {
  const form = body instanceof FormData
  const headers = body && !form ? { 'Content-Type': 'application/json' } : undefined
  let response
  try {
    response = await fetch('/api' + path, {
      credentials: 'same-origin',
      headers,
      body: form || !body ? body : JSON.stringify(body),
      ...options,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('暂时无法连接服务，请稍后重试')
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok || data === null && path !== '/auth/me') {
    throw new ApiError(data?.detail || '请求失败，请稍后重试', response.status)
  }
  return data
}

export function withPhoto(data, photo) {
  const form = new FormData()
  form.set('data', JSON.stringify(data))
  if (photo) form.set('photo', photo)
  return form
}
