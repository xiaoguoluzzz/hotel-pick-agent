import { useEffect } from 'react'
import Navbar from './Navbar.jsx'
import Footer from './Footer.jsx'
import { syncAuthUser } from '../lib/api.js'

const DARK_THEME_PAGES = new Set([
  'home',
  'demo',
  'features',
  'scoring',
  'faq',
  'about',
  'login',
  'account',
])

export default function PageShell({ activePage, children }) {
  useEffect(() => {
    if (DARK_THEME_PAGES.has(activePage)) {
      document.documentElement.dataset.theme = 'obsidian'
    } else {
      delete document.documentElement.dataset.theme
    }
    syncAuthUser()
    const hash = window.location.hash
    if (hash) {
      const target = document.getElementById(hash.slice(1))
      if (target) {
        requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }))
      }
    }
  }, [activePage])

  return (
    <>
      <a className="skip-link" href="#main">
        跳到主要内容
      </a>
      <Navbar activePage={activePage} />
      <main id="main">{children}</main>
      <Footer />
    </>
  )
}
