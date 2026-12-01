import HeroPanel from '../components/HeroPanel.jsx'
import {
  IconCheck,
  IconPart,
  IconDash,
  IconClock,
  IconDownload,
} from '../components/Icons.jsx'
import { DESKTOP_DOWNLOAD_URL } from '../lib/api.js'
import { usePageTitle } from '../lib/usePageTitle.js'
import { BENCHMARKS, COMPARE_ROWS } from '../data/content.js'
import { HOTELS } from '../data/hotels.js'
import { scoreHotels } from '../lib/score.js'

const COMPARE_HEADS = ['酒店优选智能体', 'OTA 平台', '通用 AI', '比价工具']

const SHANGHAI_TOP1 = scoreHotels(
  HOTELS.filter((h) => h.city === '上海' && h.price <= 500),
  { price: 18, rating: 20, location: 32, facility: 10, sentiment: 12, pref: 8 },
)[0]

const MESSY_FILTERS = [
  { label: '¥300–500', on: true },
  { label: '4.5 分+', on: true },
  { label: '含早餐', on: true },
  { label: '距地铁 < 1 km', on: true },
  { label: '免费取消', on: false },
  { label: '可开发票', on: true },
  { label: '双床房', on: false },
  { label: '评分优先', on: false },
]

function ToneIcon({ tone }) {
  if (tone === 'yes') return <IconCheck size={16} />
  if (tone === 'part') return <IconPart size={16} />
  return <IconDash size={16} />
}

export default function Home() {
  usePageTitle('一句话，选对酒店')

  return (
    <>
      <section className="hero bg-grid-light">
        <div className="wrap hero__grid">
          <div>
            <h1>
              <span>选酒店，</span>
              <span>这次走直线。</span>
            </h1>
            <p className="lead hero__lead">
              一句话说出需求，自动追问、公开比选、六维打分，给你带理由的推荐清单。
            </p>
            <div className="hero__ctas">
              <a href="/demo.html" className="btn btn--lg">
                立即体验
              </a>
              <a
                href={DESKTOP_DOWNLOAD_URL}
                download
                className="btn btn--lg btn--ghost"
              >
                <IconDownload size={17} />
                下载桌面版
              </a>
              <a href="/features.html" className="btn btn--lg btn--ghost">
                了解产品功能
              </a>
            </div>
            <p className="hero__meta">
              目标 <b>2 分钟</b>出榜 · 比较 <b>30–50 家</b>候选 · <b>六维评分</b> · 在线体验 <b>5 次/日</b> · 桌面版自带 API <b>不限次</b> · 首期携程，不涉及预订支付。
            </p>
          </div>
          <HeroPanel />
        </div>
      </section>

      <section className="section detours">
        <div className="wrap">
          <div className="sec-head">
            <h2>告别繁琐筛选与广告干扰</h2>
            <p className="lead">把十几项筛选和跨页翻点评，收拢成一句话与一次确认。</p>
          </div>
          <div className="detour-duo">
            <div className="detour-panel detour-panel--messy">
              <div className="detour-panel__head">
                <h3>过去：筛选器与推广位</h3>
                <span className="tag">约 15–25 分钟</span>
              </div>
              <div className="messy-ui" aria-hidden="true">
                <div className="messy-tabs">
                  <span className="messy-tab messy-tab--active">平台 A</span>
                  <span className="messy-tab">平台 B</span>
                  <span className="messy-tab">点评攻略</span>
                  <span className="messy-tab">地图测距</span>
                </div>
                <div className="messy-filters">
                  {MESSY_FILTERS.map((f) => (
                    <span
                      key={f.label}
                      className={`messy-filter${f.on ? ' messy-filter--on' : ''}`}
                    >
                      {f.label}
                    </span>
                  ))}
                </div>
                <div className="messy-list">
                  <div className="messy-item messy-item--ad">
                    <span>
                      <span className="messy-ad-badge">广告</span>
                      <span className="messy-item__title">某精选推广酒店</span>
                    </span>
                    <span className="num">¥548/晚</span>
                  </div>
                  <div className="messy-item">
                    <span className="messy-item__title">黑盒排序 · 逐条翻点评</span>
                    <span>第 1/12 页</span>
                  </div>
                </div>
              </div>
              <p className="detour-caption">改一项重排一次，推广位混在结果里。</p>
            </div>

            <div className="detour-panel detour-panel--straight">
              <div className="detour-panel__head">
                <h3>现在：一句需求，一次确认</h3>
                <span className="tag tag--green">约 2 分钟内出榜</span>
              </div>
              <div className="straight-flow">
                <div className="straight-step">
                  <div className="straight-step__label">
                    <span>01 自然语言输入</span>
                  </div>
                  <p className="straight-step__text">
                    「周五上海外滩住一晚，1 人，500 内，近地铁含早。」
                  </p>
                </div>

                <div className="straight-step">
                  <div className="straight-step__label">
                    <span>02 条件确认卡</span>
                  </div>
                  <div className="straight-chips">
                    <span className="tag tag--green">上海 · 外滩</span>
                    <span className="tag">周五 1 晚</span>
                    <span className="tag">≤ ¥500</span>
                    <span className="tag">近地铁 + 含早</span>
                  </div>
                </div>

                {SHANGHAI_TOP1 && (
                  <div className="straight-step straight-step--result">
                    <div className="straight-step__label">
                      <span>03 可解释结果</span>
                      <span className="num">TOP 1 · {SHANGHAI_TOP1.score.toFixed(1)}</span>
                    </div>
                    <div className="result-row result-row--compact">
                      <span className="result-row__rank result-row__rank--top">01</span>
                      <span className="result-row__body">
                        <span className="result-row__top">
                          <span className="result-row__name">{SHANGHAI_TOP1.name}</span>
                          <span className="result-row__area">{SHANGHAI_TOP1.area}</span>
                        </span>
                        <span className="result-row__meta">
                          <span>
                            ¥<b>{SHANGHAI_TOP1.price}</b>/晚
                          </span>
                          <span>
                            评分 <b>{SHANGHAI_TOP1.rating.toFixed(1)}</b>
                          </span>
                          <span>
                            距地铁 <b>{SHANGHAI_TOP1.distMetro}</b> m
                          </span>
                        </span>
                      </span>
                      <span className="score-plate">{SHANGHAI_TOP1.score.toFixed(1)}</span>
                    </div>
                  </div>
                )}
              </div>
              <p className="detour-caption">确认后评分出榜，不满意接着说。</p>
            </div>
          </div>
        </div>
      </section>

      <section className="section benchmarks" id="scenarios">
        <div className="wrap">
          <div className="sec-head">
            <h2>三类高频场景，决策效率对比</h2>
            <p className="lead">基于内部典型任务走查记录，用时随网络与条件变化。</p>
          </div>
          <div className="bench-grid">
            {BENCHMARKS.map((b) => (
              <article className="bench-card" key={b.id}>
                <div className="bench-card__head">
                  <h3>{b.scene}</h3>
                  <span className="tag tag--green">{b.tag}</span>
                </div>
                <p className="bench-card__desc">{b.desc}</p>
                <div className="bench-metrics">
                  <div className="bench-metric">
                    <span className="bench-metric__label">传统筛选</span>
                    <span className="bench-metric__val">{b.manualTime}</span>
                  </div>
                  <div className="bench-metric">
                    <span className="bench-metric__label">智能体出榜</span>
                    <span className="bench-metric__val bench-metric__val--us">
                      {b.agentTime}
                    </span>
                  </div>
                </div>
                <div className="bench-card__foot">
                  <IconClock size={15} />
                  <span>{b.proof}</span>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="section compare" id="compare">
        <div className="wrap">
          <div className="sec-head">
            <h2>和现有工具比，差在哪、强在哪</h2>
            <p className="lead">不做全能旅行规划，只把「选酒店」这一步做透。</p>
          </div>
          <div className="compare__scroll">
            <table className="cmp-table">
              <thead>
                <tr>
                  <th scope="col">能力</th>
                  {COMPARE_HEADS.map((h, i) => (
                    <th scope="col" key={h} className={i === 0 ? 'us' : ''}>
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {COMPARE_ROWS.map((row) => (
                  <tr key={row.label}>
                    <th scope="row">{row.label}</th>
                    {row.cells.map((c, i) => (
                      <td key={i} className={i === 0 ? 'us' : ''}>
                        <span
                          className={`cmp-cell ${
                            c.tone === 'yes'
                              ? 'cmp-yes'
                              : c.tone === 'no'
                                ? 'cmp-no'
                                : 'cmp-part'
                          }`}
                        >
                          <ToneIcon tone={c.tone} />
                          {c.text}
                        </span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="scroll-hint">左右滑动查看全部</p>
          <p className="small compare__note">
            对比基于公开资料整理（截至 2026 年 10 月），请以各产品官方信息为准。
          </p>
        </div>
      </section>
    </>
  )
}
