import { useEffect, useState } from 'react'
import { usePageTitle } from '../lib/usePageTitle.js'

export default function DocPage({ title, updated, note, sections }) {
  usePageTitle(title)
  const [active, setActive] = useState(sections[0]?.id)

  useEffect(() => {
    const els = sections
      .map((s) => document.getElementById(s.id))
      .filter(Boolean)
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) setActive(e.target.id)
        })
      },
      { rootMargin: '-15% 0px -70% 0px' },
    )
    els.forEach((el) => io.observe(el))
    return () => io.disconnect()
  }, [sections])

  return (
    <section className="doc">
      <div className="wrap">
        <div className="page-head" style={{ paddingBottom: 0 }}>
          <h1>{title}</h1>
          <p className="small">
            更新日期：{updated} · 版本 1.0 · 适用于「酒店优选智能体」服务
          </p>
        </div>
        <div className="doc__grid">
          <nav className="doc__toc" aria-label="章节目录">
            {sections.map((s) => (
              <a
                key={s.id}
                href={`#${s.id}`}
                className={active === s.id ? 'is-active' : ''}
                onClick={(e) => {
                  e.preventDefault()
                  document
                    .getElementById(s.id)
                    ?.scrollIntoView({ block: 'start' })
                }}
              >
                {s.toc}
              </a>
            ))}
          </nav>
          <div className="doc__body">
            <div className="doc__note">{note}</div>
            {sections.map((s) => (
              <section id={s.id} key={s.id}>
                <h2>{s.heading}</h2>
                {s.content}
              </section>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
