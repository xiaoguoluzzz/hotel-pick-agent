import { useEffect, useState } from 'react'
import { api } from '../lib/api.js'
import {
  clearAuthSession,
  getAuthToken,
  getCachedUser,
  setAuthSession,
  updateCachedUser,
} from '../lib/auth.js'
import { usePageTitle } from '../lib/usePageTitle.js'

const FACILITY_OPTIONS = ['含早餐', '泳池', '健身房', '免费停车', '近地铁']

function normalizePrefs(raw) {
  const p = raw && typeof raw === 'object' ? raw : {}
  return {
    likes_facilities: Array.isArray(p.likes_facilities) ? p.likes_facilities : [],
    prefer_near_metro: Boolean(p.prefer_near_metro),
    typical_budget: p.typical_budget ? String(p.typical_budget) : '',
    note: typeof p.note === 'string' ? p.note : '',
  }
}

export default function AccountPage() {
  usePageTitle('个人中心')

  const [user, setUser] = useState(() => getCachedUser())
  const [loading, setLoading] = useState(true)

  // 基本资料
  const [nickname, setNickname] = useState(() => getCachedUser()?.nickname || '')
  const [profileBusy, setProfileBusy] = useState(false)
  const [profileStatus, setProfileStatus] = useState({ type: '', text: '' })

  // 长期住宿偏好
  const [prefs, setPrefs] = useState(() => normalizePrefs(getCachedUser()?.prefs))
  const [prefsBusy, setPrefsBusy] = useState(false)
  const [prefsStatus, setPrefsStatus] = useState({ type: '', text: '' })

  // 修改密码
  const [currentPwd, setCurrentPwd] = useState('')
  const [newPwd, setNewPwd] = useState('')
  const [confirmPwd, setConfirmPwd] = useState('')
  const [pwdBusy, setPwdBusy] = useState(false)
  const [pwdStatus, setPwdStatus] = useState({ type: '', text: '' })

  // 永久注销账号
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [deletePwd, setDeletePwd] = useState('')
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  useEffect(() => {
    if (!getAuthToken()) {
      window.location.replace('/login.html?next=/account.html')
      return
    }
    let alive = true
    api
      .authMe()
      .then((me) => {
        if (!alive) return
        setUser(me)
        setNickname(me.nickname || '')
        setPrefs(normalizePrefs(me.prefs))
        updateCachedUser(me)
        setLoading(false)
      })
      .catch((err) => {
        if (!alive) return
        if (err?.status === 401) {
          window.location.replace('/login.html?next=/account.html')
          return
        }
        setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [])

  const handleLogout = () => {
    clearAuthSession()
    window.location.href = '/'
  }

  const handleSaveProfile = async (e) => {
    e.preventDefault()
    if (profileBusy) return
    const clean = nickname.trim()
    if (!clean) {
      setProfileStatus({ type: 'error', text: '昵称不能为空。' })
      return
    }
    setProfileBusy(true)
    setProfileStatus({ type: '', text: '' })
    try {
      const updated = await api.authUpdateMe({ nickname: clean })
      setUser(updated)
      setNickname(updated.nickname)
      updateCachedUser(updated)
      setProfileStatus({ type: 'ok', text: '昵称已保存。' })
    } catch (err) {
      setProfileStatus({ type: 'error', text: err.message || '保存失败，请稍后重试。' })
    } finally {
      setProfileBusy(false)
    }
  }

  const toggleFacility = (label) => {
    setPrefs((prev) => {
      const exists = prev.likes_facilities.includes(label)
      return {
        ...prev,
        likes_facilities: exists
          ? prev.likes_facilities.filter((x) => x !== label)
          : [...prev.likes_facilities, label],
      }
    })
  }

  const handleSavePrefs = async (e) => {
    e.preventDefault()
    if (prefsBusy) return
    setPrefsBusy(true)
    setPrefsStatus({ type: '', text: '' })

    const nextPrefs = {}
    if (prefs.likes_facilities.length) {
      nextPrefs.likes_facilities = prefs.likes_facilities
    }
    if (prefs.prefer_near_metro) {
      nextPrefs.prefer_near_metro = true
    }
    const budgetNum = parseInt(prefs.typical_budget, 10)
    if (!Number.isNaN(budgetNum) && budgetNum >= 50 && budgetNum <= 50000) {
      nextPrefs.typical_budget = budgetNum
    }
    if (prefs.note.trim()) {
      nextPrefs.note = prefs.note.trim().slice(0, 120)
    }

    try {
      const updated = await api.authUpdateMe({ prefs: nextPrefs })
      setUser(updated)
      setPrefs(normalizePrefs(updated.prefs))
      updateCachedUser(updated)
      setPrefsStatus({ type: 'ok', text: '长期偏好已更新，新对话将自动应用。' })
    } catch (err) {
      setPrefsStatus({ type: 'error', text: err.message || '保存失败，请稍后重试。' })
    } finally {
      setPrefsBusy(false)
    }
  }

  const handleClearPrefs = async () => {
    if (prefsBusy) return
    setPrefsBusy(true)
    setPrefsStatus({ type: '', text: '' })
    try {
      const updated = await api.authUpdateMe({ prefs: {} })
      setUser(updated)
      setPrefs(normalizePrefs({}))
      updateCachedUser(updated)
      setPrefsStatus({ type: 'ok', text: '已清空全部长期偏好。' })
    } catch (err) {
      setPrefsStatus({ type: 'error', text: err.message || '清空失败，请稍后重试。' })
    } finally {
      setPrefsBusy(false)
    }
  }

  const handleChangePassword = async (e) => {
    e.preventDefault()
    if (pwdBusy) return
    setPwdStatus({ type: '', text: '' })
    if (!currentPwd) {
      setPwdStatus({ type: 'error', text: '请输入当前密码。' })
      return
    }
    if (newPwd.length < 8) {
      setPwdStatus({ type: 'error', text: '新密码长度至少需要 8 位。' })
      return
    }
    if (newPwd !== confirmPwd) {
      setPwdStatus({ type: 'error', text: '两次输入的新密码不一致。' })
      return
    }

    setPwdBusy(true)
    try {
      const resp = await api.authChangePassword({
        current_password: currentPwd,
        new_password: newPwd,
      })
      setAuthSession(resp.token, resp.user)
      setUser(resp.user)
      setCurrentPwd('')
      setNewPwd('')
      setConfirmPwd('')
      setPwdStatus({
        type: 'ok',
        text: '密码已更新。本设备保持登录，其他设备需重新登录。',
      })
    } catch (err) {
      setPwdStatus({ type: 'error', text: err.message || '修改密码失败，请核对当前密码。' })
    } finally {
      setPwdBusy(false)
    }
  }

  const handleDeleteAccount = async (e) => {
    e.preventDefault()
    if (deleteBusy) return
    setDeleteError('')
    if (!deletePwd) {
      setDeleteError('请输入当前密码以确认永久注销。')
      return
    }
    setDeleteBusy(true)
    try {
      await api.authDeleteAccount(deletePwd)
      clearAuthSession()
      window.location.href = '/'
    } catch (err) {
      setDeleteError(err.message || '注销失败，请核对密码。')
      setDeleteBusy(false)
    }
  }

  const initial = (user?.nickname || user?.email || 'U').trim().slice(0, 1).toUpperCase()

  return (
    <>
      <section className="account-hero bg-grid-light">
        <div className="wrap account-hero__inner">
          <div className="account-hero__user">
            <span className="account-avatar account-avatar--lg" aria-hidden="true">
              {initial}
            </span>
            <div>
              <h1>{user?.nickname || '个人中心'}</h1>
              <p className="small">
                {user?.email || '正在同步账号信息…'}
                {user?.created_at ? ` · 注册于 ${user.created_at}` : ''}
              </p>
            </div>
          </div>
          <div className="account-hero__actions">
            <a href="/demo.html" className="btn btn--sm">
              进入对话工作台
            </a>
            <button
              type="button"
              className="btn btn--sm btn--ghost"
              onClick={handleLogout}
            >
              退出登录
            </button>
          </div>
        </div>
      </section>

      <section className="section section--tight">
        <div className="wrap">
          {loading && !user ? (
            <p className="small">正在加载个人中心…</p>
          ) : (
            <div className="account-grid">
              <article className="account-card">
                <div className="account-card__head">
                  <h2>基本资料</h2>
                  <span className="tag tag--green">邮箱账号</span>
                </div>
                <form className="auth-form" onSubmit={handleSaveProfile}>
                  <label className="auth-field">
                    <span>登录邮箱</span>
                    <input type="email" value={user?.email || ''} disabled readOnly />
                  </label>
                  <label className="auth-field">
                    <span>显示昵称</span>
                    <input
                      type="text"
                      maxLength={40}
                      value={nickname}
                      onChange={(e) => setNickname(e.target.value)}
                      placeholder="输入你的常用昵称"
                      disabled={profileBusy}
                    />
                  </label>
                  <div className="account-card__actions">
                    <button type="submit" className="btn btn--sm" disabled={profileBusy}>
                      {profileBusy ? '保存中…' : '保存资料'}
                    </button>
                    {profileStatus.text && (
                      <span
                        className={`inline-status inline-status--${profileStatus.type}`}
                        role="status"
                      >
                        {profileStatus.text}
                      </span>
                    )}
                  </div>
                </form>
              </article>

              <article className="account-card">
                <div className="account-card__head">
                  <h2>长期住宿偏好</h2>
                  <span className="tag">跨设备同步</span>
                </div>
                <p className="small">
                  对话中提及的习惯会自动沉淀到这里，也可以直接调整或一键清空。
                </p>
                <form className="auth-form" onSubmit={handleSavePrefs}>
                  <div className="auth-field">
                    <span>偏好设施</span>
                    <div className="pref-chips">
                      {FACILITY_OPTIONS.map((f) => {
                        const active = prefs.likes_facilities.includes(f)
                        return (
                          <button
                            key={f}
                            type="button"
                            className="chip"
                            aria-pressed={active}
                            onClick={() => toggleFacility(f)}
                            disabled={prefsBusy}
                          >
                            {f}
                          </button>
                        )
                      })}
                    </div>
                  </div>

                  <label className="pref-toggle">
                    <input
                      type="checkbox"
                      checked={prefs.prefer_near_metro}
                      onChange={(e) =>
                        setPrefs((p) => ({ ...p, prefer_near_metro: e.target.checked }))
                      }
                      disabled={prefsBusy}
                    />
                    <span>默认优先推荐靠近地铁站的酒店</span>
                  </label>

                  <div className="account-form-row">
                    <label className="auth-field">
                      <span>常用预算上限（元/晚）</span>
                      <input
                        type="number"
                        min={50}
                        max={50000}
                        step={10}
                        value={prefs.typical_budget}
                        onChange={(e) =>
                          setPrefs((p) => ({ ...p, typical_budget: e.target.value }))
                        }
                        placeholder="例如 400（留空表示不限）"
                        disabled={prefsBusy}
                      />
                    </label>
                    <label className="auth-field">
                      <span>补充备注</span>
                      <input
                        type="text"
                        maxLength={120}
                        value={prefs.note}
                        onChange={(e) =>
                          setPrefs((p) => ({ ...p, note: e.target.value }))
                        }
                        placeholder="例如：喜欢安静高层、隔音好"
                        disabled={prefsBusy}
                      />
                    </label>
                  </div>

                  <div className="account-card__actions">
                    <button type="submit" className="btn btn--sm" disabled={prefsBusy}>
                      {prefsBusy ? '保存中…' : '保存偏好'}
                    </button>
                    <button
                      type="button"
                      className="btn btn--sm btn--ghost"
                      onClick={handleClearPrefs}
                      disabled={prefsBusy}
                    >
                      一键清空偏好
                    </button>
                    {prefsStatus.text && (
                      <span
                        className={`inline-status inline-status--${prefsStatus.type}`}
                        role="status"
                      >
                        {prefsStatus.text}
                      </span>
                    )}
                  </div>
                </form>
              </article>

              <article className="account-card account-card--full">
                <div className="account-card__head">
                  <h2>账号安全与注销</h2>
                  <span className="tag">自主掌控数据</span>
                </div>
                <div className="security-split">
                  <form className="auth-form" onSubmit={handleChangePassword}>
                    <h3>修改密码</h3>
                    <label className="auth-field">
                      <span>当前密码</span>
                      <input
                        type="password"
                        autoComplete="current-password"
                        value={currentPwd}
                        onChange={(e) => setCurrentPwd(e.target.value)}
                        placeholder="请输入当前密码"
                        disabled={pwdBusy}
                      />
                    </label>
                    <div className="account-form-row">
                      <label className="auth-field">
                        <span>新密码（至少 8 位）</span>
                        <input
                          type="password"
                          autoComplete="new-password"
                          value={newPwd}
                          onChange={(e) => setNewPwd(e.target.value)}
                          placeholder="输入新密码"
                          disabled={pwdBusy}
                        />
                      </label>
                      <label className="auth-field">
                        <span>确认新密码</span>
                        <input
                          type="password"
                          autoComplete="new-password"
                          value={confirmPwd}
                          onChange={(e) => setConfirmPwd(e.target.value)}
                          placeholder="再次输入新密码"
                          disabled={pwdBusy}
                        />
                      </label>
                    </div>
                    <div className="account-card__actions">
                      <button type="submit" className="btn btn--sm" disabled={pwdBusy}>
                        {pwdBusy ? '更新中…' : '更新密码'}
                      </button>
                      {pwdStatus.text && (
                        <span
                          className={`inline-status inline-status--${pwdStatus.type}`}
                          role="status"
                        >
                          {pwdStatus.text}
                        </span>
                      )}
                    </div>
                  </form>

                  <div className="danger-zone">
                    <h3>永久注销账号</h3>
                    <p className="small">
                      注销将立即并永久删除你的账号、全部历史会话与已保存的住宿偏好，操作不可撤销。
                    </p>
                    {!deleteOpen ? (
                      <button
                        type="button"
                        className="btn btn--sm btn--danger"
                        onClick={() => {
                          setDeleteOpen(true)
                          setDeleteError('')
                        }}
                      >
                        申请永久注销
                      </button>
                    ) : (
                      <form className="auth-form" onSubmit={handleDeleteAccount}>
                        <label className="auth-field">
                          <span>请输入当前密码以确认注销</span>
                          <input
                            type="password"
                            autoComplete="current-password"
                            value={deletePwd}
                            onChange={(e) => setDeletePwd(e.target.value)}
                            placeholder="当前登录密码"
                            disabled={deleteBusy}
                          />
                        </label>
                        {deleteError && (
                          <div className="auth-alert auth-alert--error" role="alert">
                            {deleteError}
                          </div>
                        )}
                        <div className="account-card__actions">
                          <button
                            type="submit"
                            className="btn btn--sm btn--danger"
                            disabled={deleteBusy}
                          >
                            {deleteBusy ? '注销中…' : '确认永久注销'}
                          </button>
                          <button
                            type="button"
                            className="btn btn--sm btn--ghost"
                            onClick={() => {
                              setDeleteOpen(false)
                              setDeletePwd('')
                              setDeleteError('')
                            }}
                            disabled={deleteBusy}
                          >
                            取消
                          </button>
                        </div>
                      </form>
                    )}
                  </div>
                </div>
              </article>
            </div>
          )}
        </div>
      </section>
    </>
  )
}
