import { useEffect, useState } from 'react'
import { api } from '../lib/api.js'
import { usePageTitle } from '../lib/usePageTitle.js'

const TOKEN_KEY = 'hotelpick-admin-token'

export default function Admin() {
  usePageTitle('留言管理')
  const [token, setToken] = useState(
    () => sessionStorage.getItem(TOKEN_KEY) || '',
  )
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [busyId, setBusyId] = useState(null)

  const logout = () => {
    sessionStorage.removeItem(TOKEN_KEY)
    setToken('')
    setMessages([])
    setError('')
  }

  const load = async (tk) => {
    setLoading(true)
    setError('')
    try {
      setMessages(await api.adminMessages(tk))
    } catch (err) {
      if (err.status === 401) {
        logout()
      } else {
        setError('加载失败：请确认后端服务已启动。')
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (token) load(token)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])

  const login = async (e) => {
    e.preventDefault()
    if (!password) return
    setError('')
    try {
      const { token: tk } = await api.adminLogin(password)
      sessionStorage.setItem(TOKEN_KEY, tk)
      setPassword('')
      setToken(tk)
    } catch (err) {
      setError(err.status === 401 ? '口令不正确。' : '登录失败：请确认后端服务已启动。')
    }
  }

  const toggleRead = async (m) => {
    setBusyId(m.id)
    try {
      await api.adminUpdateMessage(token, m.id, !m.is_read)
      await load(token)
    } catch (err) {
      if (err.status === 401) logout()
      else setError('操作失败，请重试。')
    } finally {
      setBusyId(null)
    }
  }

  const remove = async (m) => {
    if (!window.confirm(`删除来自 ${m.email} 的这条留言？`)) return
    setBusyId(m.id)
    try {
      await api.adminDeleteMessage(token, m.id)
      await load(token)
    } catch (err) {
      if (err.status === 401) logout()
      else setError('删除失败，请重试。')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="section">
      <div className="wrap admin-wrap">
        <div className="page-head" style={{ paddingTop: 0 }}>
          <h1>留言管理</h1>
          <p className="lead">
            官网「联系我们」收到的留言都会存进数据库，在这里查看和处理。
          </p>
        </div>

        {!token ? (
          <form className="admin-login" onSubmit={login}>
            <label>
              管理口令
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="部署时在 backend/.env 里设置"
                autoFocus
              />
            </label>
            {error && <p className="admin-error">{error}</p>}
            <button type="submit" className="btn btn--sm">
              登录
            </button>
          </form>
        ) : (
          <>
            <div className="admin-toolbar">
              <span className="admin-meta">
                共 {messages.length} 条留言
                {loading ? ' · 加载中…' : ''}
              </span>
              <span className="admin-toolbar__actions">
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  onClick={() => load(token)}
                >
                  刷新
                </button>
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  onClick={logout}
                >
                  退出登录
                </button>
              </span>
            </div>
            {error && <p className="admin-error">{error}</p>}
            {!loading && messages.length === 0 && (
              <p className="admin-empty">还没有留言。官网提交的表单会出现在这里。</p>
            )}
            <div className="admin-list">
              {messages.map((m) => (
                <article
                  className={`admin-msg${m.is_read ? '' : ' admin-msg--unread'}`}
                  key={m.id}
                >
                  <div className="admin-msg__head">
                    <span className="admin-msg__who">
                      {m.name || '匿名访客'}
                      <span className="admin-msg__meta"> · {m.email}</span>
                    </span>
                    <span className="admin-msg__meta">
                      {m.created_at}
                      {m.is_read ? ' · 已读' : ' · 未读'}
                    </span>
                  </div>
                  <p className="admin-msg__content">{m.content}</p>
                  <div className="admin-msg__actions">
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      disabled={busyId === m.id}
                      onClick={() => toggleRead(m)}
                    >
                      {m.is_read ? '标为未读' : '标为已读'}
                    </button>
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      disabled={busyId === m.id}
                      onClick={() => remove(m)}
                    >
                      删除
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </>
        )}
      </div>
    </section>
  )
}
