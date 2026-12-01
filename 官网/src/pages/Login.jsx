import { useEffect, useState } from 'react'
import LogoMark from '../components/LogoMark.jsx'
import { IconCheck } from '../components/Icons.jsx'
import { api, getClientId } from '../lib/api.js'
import {
  clearAuthSession,
  getCachedUser,
  onAuthChange,
  safeNextUrl,
  setAuthSession,
} from '../lib/auth.js'
import { usePageTitle } from '../lib/usePageTitle.js'

function getQueryParams() {
  try {
    const params = new URLSearchParams(window.location.search)
    return {
      mode: params.get('mode') === 'register' ? 'register' : 'login',
      next: safeNextUrl(params.get('next'), '/demo.html'),
    }
  } catch {
    return { mode: 'login', next: '/demo.html' }
  }
}

export default function LoginPage() {
  const [{ mode: initialMode, next: nextUrl }] = useState(getQueryParams)
  const [tab, setTab] = useState(initialMode)
  const [user, setUser] = useState(() => getCachedUser())

  const [email, setEmail] = useState('')
  const [nickname, setNickname] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPwd, setConfirmPwd] = useState('')
  const [agreed, setAgreed] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  usePageTitle(tab === 'register' ? '注册账号' : '登录账号')

  useEffect(() => onAuthChange(setUser), [])

  const switchTab = (nextTab) => {
    setTab(nextTab)
    setError('')
    try {
      const url = new URL(window.location.href)
      if (nextTab === 'register') url.searchParams.set('mode', 'register')
      else url.searchParams.delete('mode')
      window.history.replaceState(null, '', url.pathname + url.search)
    } catch {
      // ignore
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (busy) return
    setError('')

    const cleanEmail = email.trim().toLowerCase()
    if (!cleanEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setError('请输入有效的电子邮箱地址。')
      return
    }
    if (!password) {
      setError('请输入密码。')
      return
    }
    if (tab === 'register') {
      if (password.length < 8) {
        setError('密码长度至少需要 8 位。')
        return
      }
      if (password !== confirmPwd) {
        setError('两次输入的密码不一致，请重新核对。')
        return
      }
      if (!agreed) {
        setError('请先阅读并勾选同意《隐私政策》与《用户协议》。')
        return
      }
    }

    setBusy(true)
    try {
      const clientId = getClientId()
      const resp =
        tab === 'register'
          ? await api.authRegister({
              email: cleanEmail,
              password,
              nickname: nickname.trim() || undefined,
              client_id: clientId,
            })
          : await api.authLogin({
              email: cleanEmail,
              password,
              client_id: clientId,
            })

      setAuthSession(resp.token, resp.user)
      window.location.href = nextUrl
    } catch (err) {
      if (err?.name === 'AbortError' || !err?.status) {
        setError('网络连接超时或服务暂不可用，请稍后重试。')
      } else {
        setError(err.message || (tab === 'register' ? '注册失败，请稍后重试。' : '登录失败，请核对邮箱与密码。'))
      }
    } finally {
      setBusy(false)
    }
  }

  const initial = (user?.nickname || user?.email || 'U').trim().slice(0, 1).toUpperCase()

  return (
    <section className="auth-page bg-grid-light">
      <div className="wrap auth-wrap">
        <div className="auth-card">
          <div className="auth-card__head">
            <div className="auth-card__brand">
              <LogoMark size={28} />
              <span>酒店优选智能体</span>
            </div>
            <h1>{user ? '当前已登录' : tab === 'register' ? '创建个人账号' : '欢迎回来'}</h1>
            <p className="small">
              {user
                ? '你的历史会话与住宿偏好已开启跨设备同步。'
                : '登录后自动保存历史会话，并跨设备同步住宿偏好；游客仍可免登录直接体验。'}
            </p>
          </div>

          {user ? (
            <div className="auth-logged">
              <div className="auth-logged__profile">
                <span className="account-avatar" aria-hidden="true">
                  {initial}
                </span>
                <div>
                  <strong>{user.nickname}</strong>
                  <span>{user.email}</span>
                </div>
              </div>
              <div className="auth-logged__actions">
                <a href="/demo.html" className="btn">
                  进入对话工作台
                </a>
                <a href="/account.html" className="btn btn--ghost">
                  管理账号与偏好
                </a>
                <button
                  type="button"
                  className="btn-link"
                  onClick={() => clearAuthSession()}
                >
                  退出并切换其他账号
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="auth-tabs" role="tablist" aria-label="登录或注册">
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === 'login'}
                  className={`auth-tab${tab === 'login' ? ' is-active' : ''}`}
                  onClick={() => switchTab('login')}
                >
                  邮箱登录
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === 'register'}
                  className={`auth-tab${tab === 'register' ? ' is-active' : ''}`}
                  onClick={() => switchTab('register')}
                >
                  免费注册
                </button>
              </div>

              <form className="auth-form" onSubmit={handleSubmit} noValidate>
                <label className="auth-field">
                  <span>电子邮箱</span>
                  <input
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.com"
                    required
                    disabled={busy}
                  />
                </label>

                {tab === 'register' && (
                  <label className="auth-field">
                    <span>昵称（选填）</span>
                    <input
                      type="text"
                      maxLength={40}
                      autoComplete="nickname"
                      value={nickname}
                      onChange={(e) => setNickname(e.target.value)}
                      placeholder="不填将默认使用邮箱前缀"
                      disabled={busy}
                    />
                  </label>
                )}

                <label className="auth-field">
                  <span>密码</span>
                  <input
                    type="password"
                    autoComplete={tab === 'register' ? 'new-password' : 'current-password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={tab === 'register' ? '至少 8 位字符' : '请输入登录密码'}
                    required
                    disabled={busy}
                  />
                </label>

                {tab === 'register' && (
                  <>
                    <label className="auth-field">
                      <span>确认密码</span>
                      <input
                        type="password"
                        autoComplete="new-password"
                        value={confirmPwd}
                        onChange={(e) => setConfirmPwd(e.target.value)}
                        placeholder="再次输入密码"
                        required
                        disabled={busy}
                      />
                    </label>

                    <label className="auth-agree">
                      <input
                        type="checkbox"
                        checked={agreed}
                        onChange={(e) => setAgreed(e.target.checked)}
                        disabled={busy}
                      />
                      <span>
                        我已阅读并同意{' '}
                        <a href="/privacy.html" target="_blank" rel="noreferrer">
                          隐私政策
                        </a>{' '}
                        与{' '}
                        <a href="/terms.html" target="_blank" rel="noreferrer">
                          用户协议
                        </a>
                      </span>
                    </label>
                  </>
                )}

                {error && (
                  <div className="auth-alert auth-alert--error" role="alert">
                    {error}
                  </div>
                )}

                <button type="submit" className="btn auth-submit" disabled={busy}>
                  {busy
                    ? tab === 'register'
                      ? '正在创建账号…'
                      : '正在登录…'
                    : tab === 'register'
                      ? '立即注册并进入工作台'
                      : '登录'}
                </button>
              </form>

              <ul className="auth-perks">
                <li>
                  <IconCheck size={14} />
                  <span>注册/登录后自动合并本机游客偏好</span>
                </li>
                <li>
                  <IconCheck size={14} />
                  <span>随时可在个人中心一键清空数据或永久注销账号</span>
                </li>
              </ul>

              <div className="auth-card__foot">
                <span>暂不登录？</span>
                <a href="/demo.html">以游客身份继续体验</a>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  )
}
