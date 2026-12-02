import axios from 'axios'

// 开发期：走 Vite 的 /api 代理（同源，无 CORS）
// 桌面打包后：页面是 file://，必须直连后端
const baseURL =
  import.meta.env.VITE_API_BASE ??
  (typeof window !== 'undefined' && window.location.protocol === 'file:'
    ? 'http://127.0.0.1:8000'
    : '')

const http = axios.create({
  baseURL,
  timeout: 15000,
  withCredentials: true
})

// 统一错误形状：{ status, code, message, detail }
http.interceptors.response.use(
  (res) => res,
  (error) => {
    const status = error.response?.status ?? 0
    const data = error.response?.data ?? {}
    const normalized = {
      status,
      code: data.code ?? (status === 0 ? 'NETWORK_ERROR' : 'HTTP_ERROR'),
      message:
        data.message ??
        (status === 0
          ? '无法连接服务器，请检查后端是否已启动'
          : `请求失败（${status}）`),
      detail: data.detail ?? null
    }
    return Promise.reject(normalized)
  }
)

export default http
