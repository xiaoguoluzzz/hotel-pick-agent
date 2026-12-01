// 跨多页共享的用户登录态管理（localStorage + auth-changed 事件广播）
const TOKEN_KEY = 'hp_auth_token'
const USER_KEY = 'hp_auth_user'
const AUTH_EVENT = 'hp-auth-changed'

export function getAuthToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || ''
  } catch {
    return ''
  }
}

export function getCachedUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

function notifyAuth(user) {
  window.dispatchEvent(new CustomEvent(AUTH_EVENT, { detail: { user } }))
}

export function setAuthSession(token, user) {
  try {
    localStorage.setItem(TOKEN_KEY, token)
    localStorage.setItem(USER_KEY, JSON.stringify(user))
  } catch {
    // 隐私浏览模式等存储受限时仅内存通知
  }
  notifyAuth(user)
}

export function updateCachedUser(user) {
  try {
    localStorage.setItem(USER_KEY, JSON.stringify(user))
  } catch {
    // ignore
  }
  notifyAuth(user)
}

export function clearAuthSession() {
  try {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  } catch {
    // ignore
  }
  notifyAuth(null)
}

export function onAuthChange(listener) {
  const onCustom = (e) => listener(e.detail?.user ?? getCachedUser())
  const onStorage = (e) => {
    if (e.key === TOKEN_KEY || e.key === USER_KEY) {
      listener(getCachedUser())
    }
  }
  window.addEventListener(AUTH_EVENT, onCustom)
  window.addEventListener('storage', onStorage)
  return () => {
    window.removeEventListener(AUTH_EVENT, onCustom)
    window.removeEventListener('storage', onStorage)
  }
}

export function safeNextUrl(raw, fallback = '/demo.html') {
  if (!raw || typeof raw !== 'string') return fallback
  const trimmed = raw.trim()
  if (!trimmed.startsWith('/') || trimmed.startsWith('//')) return fallback
  return trimmed
}
