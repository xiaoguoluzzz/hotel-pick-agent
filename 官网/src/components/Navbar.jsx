import { useEffect, useState } from 'react'
import LogoMark from './LogoMark.jsx'
import { IconDownload } from './Icons.jsx'
import { DESKTOP_DOWNLOAD_URL } from '../lib/api.js'
import { getCachedUser, onAuthChange } from '../lib/auth.js'

const LINKS = [
  { id: 'home', href: '/', label: '首页' },
  { id: 'features', href: '/features.html', label: '产品功能' },
  { id: 'faq', href: '/faq.html', label: '常见问题' },
  { id: 'about', href: '/about.html', label: '关于我们' },
]

export default function Navbar({ activePage = 'home' }) {
  const [open, setOpen] = useState(false)
  const [user, setUser] = useState(() => getCachedUser())

  useEffect(() => onAuthChange(setUser), [])

  const initial = (user?.nickname || user?.email || 'U').trim().slice(0, 1).toUpperCase()

  return (
    <header className="nav">
      <div className="wrap nav__inner">
        <a href="/" className="nav__logo" aria-label="酒店优选智能体 首页">
          <LogoMark />
          <span className="nav__logo-name">酒店优选智能体</span>
        </a>
        <nav className="nav__links" aria-label="主导航">
          {LINKS.map((l) => (
            <a
              key={l.id}
              href={l.href}
              aria-current={activePage === l.id ? 'page' : undefined}
              className={`nav__link${activePage === l.id ? ' is-active' : ''}`}
            >
              {l.label}
            </a>
          ))}
          <a
            href={DESKTOP_DOWNLOAD_URL}
            download
            className="nav__link nav__link--download"
          >
            <IconDownload size={14} />
            桌面版下载
          </a>
        </nav>

        <div className="nav__actions">
          {user ? (
            <a
              href="/account.html"
              aria-current={activePage === 'account' ? 'page' : undefined}
              className={`nav__user${activePage === 'account' ? ' is-active' : ''}`}
              title={`个人中心 · ${user.email}`}
            >
              <span className="nav__avatar" aria-hidden="true">
                {initial}
              </span>
              <span className="nav__user-name">{user.nickname}</span>
            </a>
          ) : (
            <a
              href="/login.html"
              aria-current={activePage === 'login' ? 'page' : undefined}
              className="btn btn--sm btn--ghost nav__auth"
            >
              登录
            </a>
          )}
          <a
            href="/demo.html"
            aria-current={activePage === 'demo' ? 'page' : undefined}
            className={`btn btn--sm nav__cta${
              activePage === 'demo' ? ' nav__cta--active' : ''
            }`}
          >
            {activePage === 'demo' ? '对话工作台' : '立即体验'}
          </a>
        </div>

        <button
          type="button"
          className="nav__burger"
          aria-label={open ? '收起菜单' : '展开菜单'}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
        >
          <span />
          <span />
          <span />
        </button>
      </div>
      {open && (
        <div className="nav__mobile">
          <nav className="wrap nav__mobile-inner" aria-label="移动端导航">
            {LINKS.map((l) => (
              <a
                key={l.id}
                href={l.href}
                aria-current={activePage === l.id ? 'page' : undefined}
              >
                {l.label}
              </a>
            ))}
            <a href={DESKTOP_DOWNLOAD_URL} download>
              桌面版下载
            </a>
            {user ? (
              <a href="/account.html">个人中心（{user.nickname}）</a>
            ) : (
              <a href="/login.html">登录 / 注册</a>
            )}
            <a href="/demo.html">立即体验</a>
          </nav>
        </div>
      )}
    </header>
  )
}
