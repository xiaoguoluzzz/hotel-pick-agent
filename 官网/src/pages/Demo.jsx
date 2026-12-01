import { useCallback, useEffect, useState } from 'react'
import DemoChat from '../components/DemoChat.jsx'
import { usePageTitle } from '../lib/usePageTitle.js'
import {
  IconArrowRight,
  IconClose,
  IconDownload,
} from '../components/Icons.jsx'
import { api, DESKTOP_DOWNLOAD_URL } from '../lib/api.js'
import { getAuthToken, getCachedUser, onAuthChange } from '../lib/auth.js'

const LIVE_CITIES = ['杭州', '上海', '北京', '成都', '广州', '天津']

export default function DemoPage() {
  usePageTitle('对话选店工作台')
  const [user, setUser] = useState(() => getCachedUser())
  const [sessions, setSessions] = useState([])
  const [sessionsLoading, setSessionsLoading] = useState(false)
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [resetKey, setResetKey] = useState(0)

  useEffect(() => onAuthChange(setUser), [])

  const fetchSessions = useCallback(async () => {
    if (!getAuthToken()) {
      setSessions([])
      return
    }
    setSessionsLoading(true)
    try {
      const list = await api.listSessions()
      setSessions(Array.isArray(list) ? list : [])
    } catch {
      // ignore when offline or 401 cleared
    } finally {
      setSessionsLoading(false)
    }
  }, [])

  useEffect(() => {
    if (user) {
      fetchSessions()
    } else {
      setSessions([])
      setActiveSessionId(null)
    }
  }, [user, fetchSessions])

  const handleSessionSaved = useCallback(
    (sessionId) => {
      if (!getAuthToken()) return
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
      await api.deleteSession(sessionId)
      setSessions((list) => list.filter((s) => s.id !== sessionId))
      if (activeSessionId === sessionId) {
        setActiveSessionId(null)
        setResetKey((k) => k + 1)
      }
    } catch {
      // ignore
    }
  }

  return (
    <>
      <section className="demo-hero bg-grid-dark">
        <div className="wrap demo-hero__inner">
          <div className="demo-hero__main">
            <div className="demo-hero__pills">
              <span className="demo-status-pill">
                <span className="demo-status-pill__dot" aria-hidden="true" />
                {user ? `已登录 · ${user.nickname}` : '实时解析 · 游客可用，登录同步历史'}
              </span>
              <span className="demo-city-list">
                6 城实采：{LIVE_CITIES.join(' / ')}
              </span>
            </div>
            <h1>对话选店工作台</h1>
            <p className="lead">
              {user
                ? '直接输入你的出行与住宿需求，历史会话与长期偏好自动同步。'
                : '直接输入你的出行城市、入住日期与预算偏好，确认条件后输出六维推荐清单。'}
            </p>
          </div>
        </div>
      </section>

      <section className="workbench">
        <div className="wrap workbench__grid workbench__grid--auth">
          <aside
            className="workbench__rail"
            aria-label={user ? '历史会话与桌面版下载' : '账号登录与桌面版下载'}
          >
            {user ? (
              <div className="rail-card rail-card--sessions">
                <div className="rail-card__head">
                  <h2>我的历史会话</h2>
                  <button
                    type="button"
                    className="chip chat__pill-btn"
                    onClick={handleNewChat}
                  >
                    + 新建对话
                  </button>
                </div>

                {sessionsLoading && sessions.length === 0 ? (
                  <p className="rail-card__desc">正在同步历史会话…</p>
                ) : sessions.length === 0 ? (
                  <p className="rail-card__desc">
                    暂无历史记录。发送需求后，对话会自动保存在这里。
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

                <div className="rail-links">
                  <a href="/account.html" className="rail-link">
                    <span>管理账号与长期住宿偏好</span>
                    <IconArrowRight size={14} />
                  </a>
                </div>
              </div>
            ) : (
              <div className="rail-card guest-cta-card">
                <div className="rail-card__head">
                  <h2>保存历史与偏好</h2>
                  <span className="tag tag--green">可选登录</span>
                </div>
                <p className="rail-card__desc">
                  当前为游客模式，可直接体验。登录后自动保存历史会话，并在多设备间同步住宿偏好。
                </p>
                <div className="guest-cta-card__actions">
                  <a href="/login.html?next=/demo.html" className="btn btn--sm">
                    登录
                  </a>
                  <a
                    href="/login.html?mode=register&next=/demo.html"
                    className="btn btn--sm btn--ghost"
                  >
                    免费注册
                  </a>
                </div>
              </div>
            )}

            <div className="rail-card rail-card--desktop">
              <div className="rail-card__head">
                <h2>Windows 桌面独立版</h2>
                <span className="tag tag--green">自带 API 无限用</span>
              </div>
              <p className="rail-card__desc">
                在线版每日免费体验 5 次。下载免安装桌面版，填入自己的大模型 API Key 即可本地无限畅用，并支持同步最新酒店库。
              </p>
              <div className="rail-card__actions">
                <a
                  href={DESKTOP_DOWNLOAD_URL}
                  download
                  className="btn btn--sm btn--ghost"
                >
                  <IconDownload size={14} />
                  下载桌面版 (.zip)
                </a>
              </div>
            </div>
          </aside>

          <div className="workbench__main">
            <DemoChat
              tall
              user={user}
              activeSessionId={activeSessionId}
              resetKey={resetKey}
              onSessionSaved={handleSessionSaved}
              onSessionReset={() => setActiveSessionId(null)}
            />
          </div>
        </div>
      </section>
    </>
  )
}
