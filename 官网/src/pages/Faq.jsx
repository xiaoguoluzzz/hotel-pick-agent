import { useMemo, useState } from 'react'
import { FAQS, CONTACT_EMAIL } from '../data/content.js'
import { usePageTitle } from '../lib/usePageTitle.js'
import { IconSearch } from '../components/Icons.jsx'

const GROUPS = [
  { id: 'all', name: '全部分类', cat: null },
  { id: 'data', name: '数据与来源', cat: '数据' },
  { id: 'score', name: '评分与推荐', cat: '评分' },
  { id: 'privacy', name: '隐私与安全', cat: '隐私' },
  { id: 'usage', name: '使用与联系', cat: '使用' },
]

export default function Faq() {
  usePageTitle('常见问题')
  const [query, setQuery] = useState('')
  const [activeCat, setActiveCat] = useState(null)

  const trimmed = query.trim().toLowerCase()

  const visibleGroups = useMemo(() => {
    return GROUPS.filter((g) => g.cat && (!activeCat || g.cat === activeCat))
      .map((g) => {
        const items = FAQS.filter((f) => {
          if (f.cat !== g.cat) return false
          if (!trimmed) return true
          return (
            f.q.toLowerCase().includes(trimmed) ||
            f.a.toLowerCase().includes(trimmed)
          )
        })
        return { ...g, items }
      })
      .filter((g) => g.items.length > 0)
  }, [activeCat, trimmed])

  const totalMatches = visibleGroups.reduce((acc, g) => acc + g.items.length, 0)

  const openContact = () => {
    window.dispatchEvent(new CustomEvent('open-contact-modal'))
  }

  return (
    <>
      <section className="faq-hero bg-grid-light">
        <div className="wrap">
          <div className="page-head" style={{ paddingBlock: 0 }}>
            <h1>常见问题</h1>
            <p className="lead">数据来源、评分依据、隐私边界，这里一次说清。</p>
          </div>
          <div className="faq-search">
            <IconSearch size={18} />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="搜索关键词：携程、隐私、权重、收费、预订…"
              aria-label="搜索常见问题"
            />
            {query && (
              <button
                type="button"
                className="btn-link"
                onClick={() => setQuery('')}
              >
                清除
              </button>
            )}
          </div>
        </div>
      </section>

      <section className="section section--tight">
        <div className="wrap faq-layout">
          <aside className="faq-sidebar" aria-label="问题分类">
            <div className="faq-sidebar__cats">
              {GROUPS.map((g) => {
                const count = g.cat
                  ? FAQS.filter((f) => f.cat === g.cat).length
                  : FAQS.length
                return (
                  <button
                    key={g.id}
                    type="button"
                    className={`faq-cat-btn${activeCat === g.cat ? ' is-active' : ''}`}
                    onClick={() => setActiveCat(g.cat)}
                  >
                    <span>{g.name}</span>
                    <span className="num">{count}</span>
                  </button>
                )
              })}
            </div>
          </aside>

          <div className="faq-main">
            {trimmed && (
              <p className="small" style={{ marginBottom: 18 }}>
                共匹配到 {totalMatches} 条解答。
              </p>
            )}

            {visibleGroups.length === 0 ? (
              <div className="faq-empty">
                <p>未找到与「{query.trim()}」匹配的问题。</p>
                <button
                  type="button"
                  className="btn btn--sm btn--ghost"
                  onClick={() => {
                    setQuery('')
                    setActiveCat(null)
                  }}
                >
                  查看全部问题
                </button>
              </div>
            ) : (
              visibleGroups.map((g) => (
                <div className="faq-group" key={g.id}>
                  <h2>{g.name}</h2>
                  <div className="faq__list">
                    {g.items.map((f) => (
                      <div className="faq__item" key={f.q}>
                        <details open={Boolean(trimmed) || undefined}>
                          <summary>
                            {f.q}
                            <span className="faq__mark" aria-hidden="true" />
                          </summary>
                          <p className="faq__a">{f.a}</p>
                        </details>
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}

            <div className="faq-contact">
              <div>
                <h2>还有其他问题？</h2>
                <p>在线留言或直接发邮件，我们会尽快回复。</p>
              </div>
              <div className="endcta__actions">
                <button
                  type="button"
                  className="btn btn--light"
                  onClick={openContact}
                >
                  在线留言
                </button>
                <a
                  className="btn btn--ghost-dark"
                  href={`mailto:${CONTACT_EMAIL}`}
                >
                  写信给我们
                </a>
              </div>
            </div>
          </div>
        </div>
      </section>
    </>
  )
}
