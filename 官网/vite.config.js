import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const rootDir = fileURLToPath(new URL('.', import.meta.url))

const MPA_PAGES = [
  'demo',
  'desktop',
  'features',
  'faq',
  'about',
  'safety',
  'privacy',
  'terms',
  'admin',
  'login',
  'account',
]

function mpaCleanUrls() {
  const rewrite = (req, _res, next) => {
    if (req.url) {
      const [pathname, search = ''] = req.url.split('?')
      const trimmed = pathname.replace(/\/+$/, '')
      const slug = trimmed.startsWith('/') ? trimmed.slice(1) : trimmed
      if (MPA_PAGES.includes(slug)) {
        req.url = `/${slug}.html${search ? `?${search}` : ''}`
      }
    }
    next()
  }
  return {
    name: 'mpa-clean-urls',
    configureServer(server) {
      server.middlewares.use(rewrite)
    },
    configurePreviewServer(server) {
      server.middlewares.use(rewrite)
    },
  }
}

export default defineConfig({
  plugins: [react(), mpaCleanUrls()],
  build: {
    rollupOptions: {
      input: {
        index: resolve(rootDir, 'index.html'),
        ...Object.fromEntries(
          MPA_PAGES.map((name) => [name, resolve(rootDir, `${name}.html`)]),
        ),
      },
    },
  },
  server: {
    // 开发时把 /api 转发给本地 FastAPI（backend 目录，端口 8000）
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
