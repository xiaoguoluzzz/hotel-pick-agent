// 后端接口客户端：支持用户 Bearer Token 自动附加，并与 /admin 管理 Token 严格隔离。
import { clearAuthSession, getAuthToken, updateCachedUser } from './auth.js'

const API_BASE = import.meta.env.VITE_API_BASE || ''

export const DESKTOP_DOWNLOAD_URL = '/downloads/HotelPick-Desktop-Win64.zip'

async function buildHttpError(resp) {
  let detail = `HTTP ${resp.status}`
  let code
  let downloadUrl
  let limit
  try {
    const data = await resp.json()
    if (typeof data?.detail === 'string') {
      detail = data.detail
    } else if (data?.detail && typeof data.detail === 'object') {
      detail = data.detail.message || detail
      code = data.detail.code
      downloadUrl = data.detail.download_url
      limit = data.detail.limit
    }
    if (!code && data?.code) code = data.code
    if (!downloadUrl && data?.download_url) downloadUrl = data.download_url
    if (limit === undefined && data?.limit !== undefined) limit = data.limit
  } catch {
    // ignore parse errors
  }
  const err = new Error(detail)
  err.status = resp.status
  if (code !== undefined) err.code = code
  if (downloadUrl !== undefined) err.downloadUrl = downloadUrl
  if (limit !== undefined) err.limit = limit
  return err
}

async function request(path, options = {}, timeoutMs = 20000) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) }

  const isAdminPath = path.startsWith('/api/admin')
  const isDesktopPath = path.startsWith('/api/desktop')
  const isPublicAuthPath = path === '/api/auth/login' || path === '/api/auth/register'
  const userToken = !isAdminPath && !isDesktopPath && !headers.Authorization ? getAuthToken() : ''
  if (userToken) {
    headers.Authorization = `Bearer ${userToken}`
  }

  try {
    const resp = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: controller.signal,
      headers,
    })
    if (!resp.ok) {
      const err = await buildHttpError(resp)
      if (resp.status === 401 && userToken && !isAdminPath && !isPublicAuthPath) {
        clearAuthSession()
      }
      throw err
    }
    if (resp.status === 204) return null
    return await resp.json()
  } finally {
    clearTimeout(timer)
  }
}

// 浏览器本地匿名标识：游客试用期跨会话记住偏好，注册/登录后可自动并入账号
export function getClientId() {
  try {
    let id = localStorage.getItem('hp_client_id')
    if (!id) {
      id = (crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`).replace(/[^A-Za-z0-9-]/g, '')
      localStorage.setItem('hp_client_id', id)
    }
    return id
  } catch {
    return undefined
  }
}

// SSE 流式对话：自动附加用户登录 Token，支持步骤回调 onStep 与回复增量回调 onDelta（自动忽略 `: ping` 心跳）
async function chatStream(payload, onStep, timeoutMs = 120000, onDelta = null) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  const headers = { 'Content-Type': 'application/json' }
  const userToken = getAuthToken()
  if (userToken) headers.Authorization = `Bearer ${userToken}`

  try {
    const resp = await fetch(`${API_BASE}/api/chat/stream`, {
      method: 'POST',
      signal: controller.signal,
      headers,
      body: JSON.stringify(payload),
    })
    if (!resp.ok) {
      const err = await buildHttpError(resp)
      if (resp.status === 401 && userToken) clearAuthSession()
      throw err
    }
    if (!resp.body) {
      const err = new Error('流式响应不可用')
      err.status = resp.status
      throw err
    }
    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let result = null
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const chunks = buffer.split('\n\n')
      buffer = chunks.pop()
      for (const chunk of chunks) {
        const line = chunk.split('\n').find((l) => l.startsWith('data: '))
        if (!line) continue
        const evt = JSON.parse(line.slice(6))
        if (evt.event === 'step') onStep?.(evt.data)
        else if (evt.event === 'delta') onDelta?.(evt.data)
        else if (evt.event === 'result') result = evt.data
        else if (evt.event === 'error') {
          const rawDetail = evt.data?.detail
          const msg =
            typeof rawDetail === 'string'
              ? rawDetail
              : rawDetail && typeof rawDetail === 'object'
                ? rawDetail.message || '对话失败'
                : '对话失败'
          const err = new Error(msg)
          err.status = evt.data?.status
          if (rawDetail && typeof rawDetail === 'object') {
            if (rawDetail.code !== undefined) err.code = rawDetail.code
            if (rawDetail.download_url !== undefined) err.downloadUrl = rawDetail.download_url
            if (rawDetail.limit !== undefined) err.limit = rawDetail.limit
          }
          throw err
        }
      }
    }
    if (!result) throw new Error('流式响应未返回结果')
    return result
  } finally {
    clearTimeout(timer)
  }
}

export async function syncAuthUser() {
  if (!getAuthToken()) return null
  try {
    const user = await api.authMe()
    updateCachedUser(user)
    return user
  } catch {
    return null
  }
}

export const api = {
  // 账号接口
  authRegister: (payload) =>
    request('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  authLogin: (payload) =>
    request('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  authMe: () => request('/api/auth/me'),
  authUpdateMe: (payload) =>
    request('/api/auth/me', { method: 'PATCH', body: JSON.stringify(payload) }),
  authChangePassword: (payload) =>
    request('/api/auth/password', { method: 'POST', body: JSON.stringify(payload) }),
  authDeleteAccount: (password) =>
    request('/api/auth/account', { method: 'DELETE', body: JSON.stringify({ password }) }),

  // 账号历史会话
  listSessions: () => request('/api/sessions'),
  getSessionMessages: (sessionId) => request(`/api/sessions/${sessionId}/messages`),
  deleteSession: (sessionId) =>
    request(`/api/sessions/${sessionId}`, { method: 'DELETE' }),

  // 对话解析 + 推荐 + 在线配额
  chat: (payload, timeoutMs = 90000) =>
    request('/api/chat', { method: 'POST', body: JSON.stringify(payload) }, timeoutMs),
  chatStream,
  getQuota: () => request('/api/quota'),

  // 公开酒店库元数据（支持跨源云端探测：不带自定义头避免触发 CORS 预检）
  getHotelsMeta: async (baseUrl = '') => {
    if (!baseUrl) return request('/api/hotels/meta')
    const cleanBase = String(baseUrl).trim().replace(/\/+$/, '')
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 8000)
    try {
      const resp = await fetch(`${cleanBase}/api/hotels/meta`, {
        signal: controller.signal,
      })
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
      return await resp.json()
    } finally {
      clearTimeout(timer)
    }
  },

  // 桌面独立版专属本地管理接口（仅 APP_MODE=desktop 挂载）
  desktopStatus: () => request('/api/desktop/status'),
  desktopSaveLlm: (payload) =>
    request('/api/desktop/llm-config', { method: 'PUT', body: JSON.stringify(payload) }),
  desktopTestLlm: (payload) =>
    request('/api/desktop/test-llm', { method: 'POST', body: JSON.stringify(payload) }, 25000),
  desktopSyncHotels: (baseUrl) =>
    request(
      '/api/desktop/sync-hotels',
      { method: 'POST', body: JSON.stringify(baseUrl ? { base_url: baseUrl } : {}) },
      35000,
    ),
  desktopSavePrefs: (prefs) =>
    request('/api/desktop/prefs', { method: 'PUT', body: JSON.stringify({ prefs }) }),
  desktopSessions: () => request('/api/desktop/sessions'),
  desktopDeleteSession: (sessionId) =>
    request(`/api/desktop/sessions/${sessionId}`, { method: 'DELETE' }),
  desktopOpenExternal: (url) =>
    request('/api/desktop/open-external', { method: 'POST', body: JSON.stringify({ url }) }),

  // 游客匿名偏好记忆
  getProfile: (clientId) => request(`/api/profile/${clientId}`),
  clearProfile: (clientId) => request(`/api/profile/${clientId}`, { method: 'DELETE' }),

  // 联系我们：公开留言提交
  sendMessage: (payload) =>
    request('/api/messages', { method: 'POST', body: JSON.stringify(payload) }),

  // 管理后台：登录与留言管理（显式传管理员 token）
  adminLogin: (password) =>
    request('/api/admin/login', { method: 'POST', body: JSON.stringify({ password }) }),
  adminMessages: (token) =>
    request('/api/admin/messages', { headers: { Authorization: `Bearer ${token}` } }),
  adminUpdateMessage: (token, id, isRead) =>
    request(`/api/admin/messages/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_read: isRead }),
      headers: { Authorization: `Bearer ${token}` },
    }),
  adminDeleteMessage: (token, id) =>
    request(`/api/admin/messages/${id}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    }),
}
