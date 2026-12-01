import { useCallback, useEffect, useMemo, useState } from 'react'
import LogoMark from '../components/LogoMark.jsx'
import DemoChat from '../components/DemoChat.jsx'
import ApiConfigModal, { getProviderLabel } from '../components/ApiConfigModal.jsx'
import {
  IconBookmark,
  IconCheck,
  IconClose,
  IconKey,
  IconRefresh,
} from '../components/Icons.jsx'
import { api } from '../lib/api.js'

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

function DesktopPrefsModal({ open, onClose, initialPrefs, onSaved }) {
  const [prefs, setPrefs] = useState(() => normalizePrefs(initialPrefs))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!open) return
    setPrefs(normalizePrefs(initialPrefs))
    setBusy(false)
    setError('')
  }, [open, initialPrefs])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape' && !busy) onClose?.()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, busy, onClose])

  if (!open) return null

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

  const handleSave = async (e) => {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')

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
      const res = await api.desktopSavePrefs(nextPrefs)
      onSaved?.(res?.prefs || {}, '本机长期偏好已更新，新对话将自动应用。')
      onClose?.()
    } catch (err) {
      setError(err.message || '保存偏好失败，请稍后重试。')
    } finally {
      setBusy(false)
    }
  }

  const handleClear = async () => {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const res = await api.desktopSavePrefs({})
      onSaved?.(res?.prefs || {}, '已清空本机保存的长期偏好。')
      onClose?.()
    } catch (err) {
      setError(err.message || '清空偏好失败，请稍后重试。')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="desktop-prefs-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose?.()
      }}
    >
      <div className="modal-card modal-card--wide">
        <div className="modal-card__head">
          <div className="api-modal__title-row">
            <IconBookmark size={17} />
            <h2 id="desktop-prefs-modal-title">本机长期住宿偏好</h2>
          </div>
          <button
            type="button"
            className="modal-card__close"
            onClick={() => !busy && onClose?.()}
            aria-label="关闭窗口"
            disabled={busy}
          >
            <IconClose size={16} />
          </button>
        </div>

        <form className="modal-card__body" onSubmit={handleSave}>
          <p className="modal-card__desc">
            设置在电脑本地持久保存的选店习惯，智能体在每轮新对话中都会默认参考。
          </p>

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
                    disabled={busy}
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
              disabled={busy}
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
                disabled={busy}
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
                disabled={busy}
              />
            </label>
          </div>

          {error && (
            <div className="api-feedback api-feedback--error" role="alert">
              {error}
            </div>
          )}

          <div className="account-card__actions">
            <button type="submit" className="btn btn--sm" disabled={busy}>
              {busy ? '保存中…' : '保存偏好'}
            </button>
            <button
              type="button"
              className="btn btn--sm btn--ghost"
              onClick={handleClear}
              disabled={busy}
            >
              一键清空
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export default function DesktopApp() {
  const [status, setStatus] = useState(null)
  const [cloudMeta, setCloudMeta] = useState(null)
  const [syncBusy, setSyncBusy] = useState(false)
  const [toast, setToast] = useState(null)
  const [apiModalOpen, setApiModalOpen] = useState(false)
  const [forceApiSetup, setForceApiSetup] = useState(false)
  const [prefsModalOpen, setPrefsModalOpen] = useState(false)

  const [sessions, setSessions] = useState([])
  const [sessionsLoading, setSessionsLoading] = useState(false)
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [resetKey, setResetKey] = useState(0)

  useEffect(() => {
    document.title = '酒店优选智能体'
    const onDocClick = (e) => {
      const anchor = e.target?.closest?.('a[href]')
      if (!anchor) return
      const href = anchor.getAttribute('href') || ''
      if (!/^https?:\/\//i.test(href)) return
      try {
        const targetUrl = new URL(href, window.location.href)
        if (targetUrl.origin !== window.location.origin) {
          e.preventDefault()
          api.desktopOpenExternal(targetUrl.href).catch(() => {
            window.open(targetUrl.href, '_blank', 'noopener,noreferrer')
          })
        }
      } catch {
        // ignore invalid url
      }
    }
    document.addEventListener('click', onDocClick, true)
    return () => document.removeEventListener('click', onDocClick, true)
  }, [])

  const showToast = useCallback((type, text) => {
    setToast({ type, text })
  }, [])

  useEffect(() => {
    if (!toast) return undefined
    const timer = setTimeout(() => setToast(null), 6500)
    return () => clearTimeout(timer)
  }, [toast])

  const fetchSessions = useCallback(async () => {
    setSessionsLoading(true)
    try {
      const list = await api.desktopSessions()
      setSessions(Array.isArray(list) ? list : [])
    } catch {
      // ignore local transient errors
    } finally {
      setSessionsLoading(false)
    }
  }, [])

  useEffect(() => {
    let alive = true
    api
      .desktopStatus()
      .then((st) => {
        if (!alive) return
        setStatus(st)
        if (!st.has_api_key) {
          setForceApiSetup(true)
          setApiModalOpen(true)
        }
        if (st.sync_base_url) {
          api
            .getHotelsMeta(st.sync_base_url)
            .then((meta) => {
              if (alive && meta) setCloudMeta(meta)
            })
            .catch(() => {
              // 离线或跨源不可达时静默忽略
            })
        }
      })
      .catch(() => {
        if (alive) {
          showToast('error', '无法连接本地桌面服务，请确认程序窗口正在运行。')
        }
      })

    fetchSessions()
    return () => {
      alive = false
    }
  }, [fetchSessions, showToast])

  const hasCloudUpdate = useMemo(() => {
    if (!status || !cloudMeta) return false
    const localCount = Number(status.hotel_count || 0)
    const cloudCount = Number(cloudMeta.total || 0)
    if (cloudCount > localCount) return true
    const localCities = new Set(status.cities || [])
    return Array.isArray(cloudMeta.cities) && cloudMeta.cities.some((c) => !localCities.has(c))
  }, [status, cloudMeta])

  const handleSyncHotels = async () => {
    if (syncBusy) return
    setSyncBusy(true)
    try {
      const res = await api.desktopSyncHotels()
      setStatus((prev) =>
        prev
          ? { ...prev, hotel_count: res.total, cities: res.cities || [] }
          : prev,
      )
      setCloudMeta((prev) =>
        prev ? { ...prev, total: res.total, cities: res.cities || [] } : prev,
      )
      showToast(
        'ok',
        `同步完成：当前共 ${res.cities.length} 城 ${res.total} 家酒店（新增 ${res.added}，更新 ${res.updated}）`,
      )
    } catch (err) {
      showToast('error', err.message || '同步云端酒店库失败，请检查网络连接。')
    } finally {
      setSyncBusy(false)
    }
  }

  const handleSessionSaved = useCallback(
    (sessionId) => {
      setActiveSessionId(sessionId)
      fetchSessions()
    },
    [fetchSessions],
  )

  const handleNewChat = () => {
    setActiveSessionId(null)
    setResetKey((k) => k + 1)
  }

  const handleDeleteSession = async (sessionId) => {
    try {
      await api.desktopDeleteSession(sessionId)
      setSessions((list) => list.filter((s) => s.id !== sessionId))
      if (activeSessionId === sessionId) {
        setActiveSessionId(null)
        setResetKey((k) => k + 1)
      }
    } catch {
      showToast('error', '删除会话失败，请稍后再试。')
    }
  }

  const desktopUser = useMemo(
    () => ({
      nickname: '桌面用户',
      prefs: status?.prefs || {},
    }),
    [status?.prefs],
  )

  const providerLabel = getProviderLabel(status?.provider)
  const cityCount = status?.cities?.length ?? 0
  const hotelCount = status?.hotel_count ?? 0

  return (
    <div className="desktop-shell">
      <header className="desktop-bar">
        <div className="wrap desktop-bar__inner">
          <div className="desktop-bar__brand">
            <LogoMark size={28} />
            <strong>酒店优选智能体</strong>
            <span className="tag tag--green">桌面独立版</span>
            {status?.has_api_key ? (
              <button
                type="button"
                className="desktop-model-pill"
                onClick={() => setApiModalOpen(true)}
                title="点击修改大模型 API 设置"
              >
                <span className="desktop-model-pill__dot" aria-hidden="true">
                  ●
                </span>
                <span>
                  {providerLabel} · {status.model}
                </span>
              </button>
            ) : status ? (
              <button
                type="button"
                className="tag tag--yellow desktop-key-warn"
                onClick={() => setApiModalOpen(true)}
              >
                未配置 API Key · 点击设置
              </button>
            ) : null}
          </div>

          <div className="desktop-bar__actions">
            <button
              type="button"
              className="btn btn--sm btn--ghost"
              onClick={handleSyncHotels}
              disabled={syncBusy}
              title="从官网公开接口增量同步最新城市与酒店快照"
            >
              <IconRefresh size={14} />
              <span>
                {syncBusy
                  ? '正在同步…'
                  : `酒店库（${cityCount} 城 · ${hotelCount} 家）`}
              </span>
              {hasCloudUpdate && !syncBusy && (
                <span className="tag tag--green desktop-sync-badge">有新数据</span>
              )}
            </button>

            <button
              type="button"
              className="btn btn--sm btn--ghost"
              onClick={() => setPrefsModalOpen(true)}
            >
              <IconBookmark size={14} />
              <span>长期偏好</span>
            </button>

            <button
              type="button"
              className="btn btn--sm"
              onClick={() => setApiModalOpen(true)}
            >
              <IconKey size={14} />
              <span>API 设置</span>
            </button>
          </div>
        </div>
      </header>

      {toast && (
        <div className="wrap desktop-toast-wrap">
          <div
            className={`desktop-toast desktop-toast--${toast.type}`}
            role="status"
          >
            <span className="desktop-toast__text">
              {toast.type === 'ok' && <IconCheck size={15} />}
              {toast.text}
            </span>
            <button
              type="button"
              className="desktop-toast__close"
              onClick={() => setToast(null)}
              aria-label="关闭提示"
            >
              <IconClose size={14} />
            </button>
          </div>
        </div>
      )}

      <main className="workbench desktop-workbench">
        <div className="wrap workbench__grid workbench__grid--auth">
          <aside className="workbench__rail" aria-label="本机历史会话">
            <div className="rail-card rail-card--sessions">
              <div className="rail-card__head">
                <h2>本机历史会话</h2>
                <button
                  type="button"
                  className="chip chat__pill-btn"
                  onClick={handleNewChat}
                >
                  + 新建对话
                </button>
              </div>

              {sessionsLoading && sessions.length === 0 ? (
                <p className="rail-card__desc">正在读取本机历史记录…</p>
              ) : sessions.length === 0 ? (
                <p className="rail-card__desc">
                  暂无历史记录。发送需求后，对话会自动保存在你的电脑本地。
                </p>
              ) : (
                <div className="session-list session-list--tall" role="list">
                  {sessions.map((s) => (
                    <div
                      key={s.id}
                      role="listitem"
                      className={`session-item${
                        activeSessionId === s.id ? ' is-active' : ''
                      }`}
                    >
                      <button
                        type="button"
                        className="session-item__main"
                        onClick={() => setActiveSessionId(s.id)}
                        title={s.title}
                      >
                        <span className="session-item__title">{s.title}</span>
                        <span className="session-item__meta">
                          {s.message_count} 条消息 · {s.updated_at}
                        </span>
                      </button>
                      <button
                        type="button"
                        className="session-item__del"
                        aria-label={`删除会话：${s.title}`}
                        title="删除该会话"
                        onClick={() => handleDeleteSession(s.id)}
                      >
                        <IconClose size={13} />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {status?.cities?.length > 0 && (
                <div className="desktop-rail-meta">
                  <span>本地覆盖城市：{status.cities.join(' / ')}</span>
                  <span>本地运行 · 不限对话次数 · 数据存储于本机 data/</span>
                </div>
              )}
            </div>
          </aside>

          <div className="workbench__main">
            <DemoChat
              desktopMode
              tall
              user={desktopUser}
              activeSessionId={activeSessionId}
              resetKey={resetKey}
              onSessionSaved={handleSessionSaved}
              onSessionReset={() => setActiveSessionId(null)}
              onRequireApiKey={() => setApiModalOpen(true)}
              onPrefsChanged={(prefs) =>
                setStatus((s) => (s ? { ...s, prefs } : s))
              }
            />
          </div>
        </div>
      </main>

      <ApiConfigModal
        open={apiModalOpen}
        onClose={() => setApiModalOpen(false)}
        initialStatus={status}
        forceSetup={forceApiSetup && !status?.has_api_key}
        onSaved={(saved) => {
          setForceApiSetup(false)
          setStatus((prev) => (prev ? { ...prev, ...saved } : saved))
          showToast(
            'ok',
            `API 配置已保存：${getProviderLabel(saved.provider)} · ${saved.model}`,
          )
        }}
      />

      <DesktopPrefsModal
        open={prefsModalOpen}
        onClose={() => setPrefsModalOpen(false)}
        initialPrefs={status?.prefs}
        onSaved={(nextPrefs, msg) => {
          setStatus((prev) => (prev ? { ...prev, prefs: nextPrefs } : prev))
          if (msg) showToast('ok', msg)
        }}
      />
    </div>
  )
}
