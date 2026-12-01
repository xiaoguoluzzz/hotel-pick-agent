import { useEffect, useMemo, useState } from 'react'
import Radar from '../components/Radar.jsx'
import { IconCheck, IconArrowRight } from '../components/Icons.jsx'
import { usePageTitle } from '../lib/usePageTitle.js'
import { HOTELS } from '../data/hotels.js'
import {
  DIMENSIONS,
  DEFAULT_WEIGHTS,
  DIM_COLORS,
  WEIGHT_PRESETS,
  scoreHotels,
} from '../lib/score.js'

const FACILITY_OPTIONS = ['含早餐', '泳池', '健身房', '免费停车', '近地铁']
const STARS = ['不限', '经济', '3 星', '4 星', '5 星']

function weightsEqual(a, b) {
  return DIMENSIONS.every((d) => a[d.key] === b[d.key])
}

function Screen({ title, children }) {
  return (
    <div className="screen">
      <div className="screen__head">
        <span className="screen__title">
          <span className="screen__dot" aria-hidden="true" />
          {title}
        </span>
        <span className="tag">示例数据</span>
      </div>
      <div className="screen__body">{children}</div>
    </div>
  )
}

function ConfirmDemo() {
  const [facilities, setFacilities] = useState(['含早餐'])
  const [star, setStar] = useState('不限')
  const [note, setNote] = useState('')

  const toggle = (f) => {
    setNote('')
    setFacilities((list) =>
      list.includes(f) ? list.filter((x) => x !== f) : [...list, f],
    )
  }

  return (
    <>
      <div className="field-row">
        <span>设施要求</span>
        <div className="chip-group">
          {FACILITY_OPTIONS.map((f) => (
            <button
              type="button"
              className="chip"
              key={f}
              aria-pressed={facilities.includes(f)}
              onClick={() => toggle(f)}
            >
              {f}
            </button>
          ))}
        </div>
      </div>
      <div className="field-row">
        <span>星级下限</span>
        <div className="star-select">
          {STARS.map((s) => (
            <button
              type="button"
              key={s}
              aria-pressed={star === s}
              onClick={() => {
                setNote('')
                setStar(s)
              }}
            >
              {s}
            </button>
          ))}
        </div>
      </div>
      <div className="confirm-card confirm-card--full">
        <div className="confirm-card__head">
          <span>条件确认卡</span>
          <span className="tag">待确认</span>
        </div>
        <dl className="confirm-card__rows">
          <div className="confirm-card__row">
            <dt>目的地</dt>
            <dd>杭州 · 西湖附近（示例）</dd>
          </div>
          <div className="confirm-card__row">
            <dt>日期</dt>
            <dd>下周三 – 周五</dd>
          </div>
          <div className="confirm-card__row">
            <dt>人数</dt>
            <dd>2 人</dd>
          </div>
          <div className="confirm-card__row">
            <dt>星级</dt>
            <dd>{star === '不限' ? '不限' : `≥ ${star}`}</dd>
          </div>
          <div className="confirm-card__row">
            <dt>设施</dt>
            <dd>{facilities.length ? facilities.join('、') : '不限'}</dd>
          </div>
        </dl>
      </div>
      <div className="feat-demo__actions">
        <button
          type="button"
          className="btn btn--sm"
          onClick={() => setNote('条件已确认，可开始查询。')}
        >
          确认查询
        </button>
        <span className="inline-note">{note}</span>
      </div>
    </>
  )
}

const COLLECT_STAGES = [
  { at: 500, text: '整理查询：杭州 · 西湖附近 → 携程', found: 0, dedup: 0, retry: 0 },
  { at: 1200, text: '检索候选：42 家', found: 42, dedup: 0, retry: 0 },
  { at: 2100, text: '获取详情：32/42（自动重试 1 次）', found: 42, dedup: 0, retry: 1 },
  { at: 2800, text: '清洗去重：剔除 3 家重复项', found: 42, dedup: 3, retry: 1 },
  { at: 3400, text: '候选就绪：39 家进入评分', found: 42, dedup: 3, retry: 1 },
]

function CollectDemo() {
  const [runKey, setRunKey] = useState(0)
  const [running, setRunning] = useState(false)
  const [doneCount, setDoneCount] = useState(0)

  useEffect(() => {
    if (runKey === 0) return undefined
    setRunning(true)
    setDoneCount(0)
    const timers = COLLECT_STAGES.map((s, i) =>
      setTimeout(() => setDoneCount(i + 1), s.at),
    )
    const end = setTimeout(() => setRunning(false), 3700)
    return () => {
      timers.forEach((t) => clearTimeout(t))
      clearTimeout(end)
    }
  }, [runKey])

  const pct = Math.round((doneCount / COLLECT_STAGES.length) * 100)
  const current = doneCount > 0 ? COLLECT_STAGES[doneCount - 1] : null

  return (
    <>
      <div className="panel-stat">
        <div>
          <span className={`num${current && current.found ? '' : ' num--idle'}`}>
            {current && current.found ? current.found : '—'}
          </span>
          <span>候选酒店</span>
        </div>
        <div>
          <span className={`num${current && current.dedup ? '' : ' num--idle'}`}>
            {current && current.dedup ? `−${current.dedup}` : '—'}
          </span>
          <span>清洗去重</span>
        </div>
        <div>
          <span className={`num${current && current.retry ? '' : ' num--idle'}`}>
            {current && current.retry ? current.retry : '—'}
          </span>
          <span>失败重试</span>
        </div>
      </div>
      <div className="collect-box collect-box--full">
        <div className="collect-box__head">
          <span>
            查询进度 {running ? '· 进行中' : runKey ? '· 已完成' : '· 待开始'}
          </span>
          <span className="num">{pct}%</span>
        </div>
        <div className="collect-box__bar">
          <div className="collect-box__fill" style={{ width: `${pct}%` }} />
        </div>
        <div className="collect-box__log" aria-live="polite">
          {doneCount === 0 && <span>点击「开始查询」查看采集流程（示例数据）。</span>}
          {COLLECT_STAGES.slice(0, doneCount).map((s, i) => (
            <span className="ok" key={i}>
              <IconCheck size={14} /> {s.text}
            </span>
          ))}
          {running && doneCount < COLLECT_STAGES.length && <span>… 执行中</span>}
        </div>
      </div>
      <div className="feat-demo__actions">
        <button
          type="button"
          className="btn btn--sm"
          onClick={() => setRunKey((k) => k + 1)}
          disabled={running}
        >
          {runKey ? '再跑一次' : '开始查询'}
        </button>
        <span className="inline-note">公开信息 · 自动重试 · 可暂停续采</span>
      </div>
    </>
  )
}

// 内嵌精简版六维评分实验台：4 预设 + 6 滑块 + 实时排名变动 + 六维雷达
function ScoreLabDemo() {
  const pool = useMemo(() => HOTELS.filter((h) => h.city === '杭州'), [])
  const [weights, setWeights] = useState({ ...DEFAULT_WEIGHTS })
  const [selectedId, setSelectedId] = useState(null)

  const baseRankMap = useMemo(() => {
    const base = scoreHotels(pool, DEFAULT_WEIGHTS)
    return Object.fromEntries(base.map((h, idx) => [h.id, idx]))
  }, [pool])

  const ranked = useMemo(() => scoreHotels(pool, weights), [pool, weights])
  const top5 = ranked.slice(0, 5)
  const selected = top5.find((h) => h.id === selectedId) || top5[0]

  const activePreset =
    WEIGHT_PRESETS.find((p) => weightsEqual(p.weights, weights))?.id || null
  const isDefault = weightsEqual(weights, DEFAULT_WEIGHTS)

  const setWeight = (key, value) => {
    setWeights((w) => ({ ...w, [key]: Number(value) }))
  }

  return (
    <div className="mini-lab">
      <div className="mini-lab__head">
        <div className="preset-row mini-lab__presets" role="group" aria-label="权重预设">
          {WEIGHT_PRESETS.map((p) => (
            <button
              type="button"
              className="chip"
              key={p.id}
              aria-pressed={activePreset === p.id}
              onClick={() => setWeights({ ...p.weights })}
            >
              {p.name}
            </button>
          ))}
        </div>
        {!isDefault && (
          <button
            type="button"
            className="btn-link"
            onClick={() => setWeights({ ...DEFAULT_WEIGHTS })}
          >
            重置
          </button>
        )}
      </div>

      <div className="mini-lab__sliders">
        {DIMENSIONS.map((d) => (
          <div className="mini-slider" key={d.key}>
            <div className="mini-slider__top">
              <label htmlFor={`f-w-${d.key}`}>
                <span
                  className="slider-row__dot"
                  style={{ background: DIM_COLORS[d.key] }}
                  aria-hidden="true"
                />
                {d.short}
              </label>
              <output htmlFor={`f-w-${d.key}`} className="num">
                {weights[d.key]}
              </output>
            </div>
            <input
              id={`f-w-${d.key}`}
              type="range"
              min="0"
              max="60"
              step="5"
              value={weights[d.key]}
              onChange={(e) => setWeight(d.key, e.target.value)}
            />
          </div>
        ))}
      </div>

      <div className="mini-lab__result">
        <div className="rank-list" role="list" aria-label="实时 Top 5 排名">
          {top5.map((h, i) => {
            const delta = baseRankMap[h.id] - i
            return (
              <button
                type="button"
                role="listitem"
                key={h.id}
                className={`rank-item rank-item--compact${
                  selected.id === h.id ? ' is-active' : ''
                }`}
                onClick={() => setSelectedId(h.id)}
                aria-pressed={selected.id === h.id}
              >
                <span className="rank-item__pos">
                  <span className="rank-item__no">0{i + 1}</span>
                  {!isDefault && delta !== 0 && (
                    <span
                      className={`rank-delta ${
                        delta > 0 ? 'rank-delta--up' : 'rank-delta--down'
                      }`}
                    >
                      {delta > 0 ? `↑${delta}` : `↓${-delta}`}
                    </span>
                  )}
                </span>
                <span>
                  <span className="rank-item__name">{h.name}</span>
                  <span className="rank-item__meta">
                    ¥{h.price} · {h.rating.toFixed(1)}分 · {h.distMetro}m
                  </span>
                </span>
                <span
                  className={`score-plate${
                    selected.id === h.id || i === 0 ? '' : ' score-plate--soft'
                  }`}
                >
                  {h.score.toFixed(1)}
                </span>
              </button>
            )
          })}
        </div>

        <figure className="mini-lab__radar">
          <Radar
            dims={selected.dims}
            caption={`${selected.name} 六维雷达`}
          />
          <figcaption>
            {selected.name} · <b className="num">{selected.score.toFixed(1)}</b> 分
          </figcaption>
        </figure>
      </div>
    </div>
  )
}

function AdjustDemo() {
  const basePool = useMemo(() => HOTELS.filter((h) => h.city === '杭州'), [])
  const [weights, setWeights] = useState({ ...DEFAULT_WEIGHTS })
  const [budget, setBudget] = useState(null)
  const [offset, setOffset] = useState(0)
  const [note, setNote] = useState('点击按钮体验：改条件、改权重、换一批。')

  const ranked = useMemo(() => {
    let pool = basePool
    if (budget) {
      const strict = basePool.filter((h) => h.price <= budget)
      pool =
        strict.length >= 3
          ? strict
          : [...basePool].sort((a, b) => a.price - b.price).slice(0, 3)
    }
    return scoreHotels(pool, weights)
  }, [basePool, weights, budget])

  const rotated =
    ranked.length > 0
      ? [...ranked.slice(offset % ranked.length), ...ranked.slice(0, offset % ranked.length)]
      : []
  const top3 = rotated.slice(0, 3)

  const adjust = (kind) => {
    if (kind === 'cheap') {
      setBudget((b) => Math.max(150, Math.round(((b || 380) * 0.85) / 10) * 10))
      setNote('判定：改查询条件（预算下调）→ 重新查询筛选。')
    } else if (kind === 'metro') {
      setWeights((w) => ({
        ...w,
        location: w.location + 15,
        price: Math.max(5, w.price - 5),
      }))
      setNote('判定：仅改权重（位置 +15）→ 本地即时重排。')
    } else {
      setOffset((o) => o + 3)
      setNote('已切换至次优备选。')
    }
  }

  return (
    <>
      <div>
        {top3.map((h, i) => (
          <div className="result-row" key={h.id}>
            <span
              className={`result-row__rank${i === 0 ? ' result-row__rank--top' : ''}`}
            >
              0{i + 1}
            </span>
            <span className="result-row__body">
              <span className="result-row__top">
                <span className="result-row__name">{h.name}</span>
                <span className="result-row__area">{h.area}</span>
              </span>
              <span className="result-row__meta">
                <span>
                  ¥<b>{h.price}</b>/晚
                </span>
                <span>
                  评分 <b>{h.rating.toFixed(1)}</b>
                </span>
                <span>
                  距地铁 <b>{h.distMetro}</b> m
                </span>
              </span>
            </span>
            <span className={`score-plate${i > 0 ? ' score-plate--soft' : ''}`}>
              {h.score.toFixed(1)}
            </span>
          </div>
        ))}
      </div>
      <div className="chip-group">
        <button type="button" className="chip" onClick={() => adjust('cheap')}>
          便宜一点
        </button>
        <button type="button" className="chip" onClick={() => adjust('metro')}>
          离地铁近
        </button>
        <button type="button" className="chip" onClick={() => adjust('batch')}>
          换一批
        </button>
      </div>
      <span className="inline-note">{note}</span>
    </>
  )
}

function PrefDemo() {
  const [prefs, setPrefs] = useState([
    { id: 'p1', label: '含早餐', on: true, src: '自动提取' },
    { id: 'p2', label: '地铁 500 m 内', on: true, src: '手动添加' },
    { id: 'p3', label: '高楼层', on: false, src: '自动提取' },
  ])
  const [note, setNote] = useState('')

  return (
    <>
      <div className="pref-list">
        {prefs.map((p) => (
          <div className="pref-item" key={p.id}>
            <span className="pref-item__label">
              {p.label}
              <span className="tag">{p.src}</span>
            </span>
            <button
              type="button"
              className="switch"
              aria-pressed={p.on}
              aria-label={`${p.label} 偏好${p.on ? '已启用' : '已停用'}`}
              onClick={() => {
                setNote('')
                setPrefs((list) =>
                  list.map((x) => (x.id === p.id ? { ...x, on: !x.on } : x)),
                )
              }}
            />
          </div>
        ))}
        {prefs.length === 0 && <p className="small">偏好已清空。</p>}
      </div>
      <div className="pref-list">
        <div className="history-row">
          <p>
            <strong>11 月 9 日 · 杭州</strong>
            西湖附近 · 2 人 · ≤¥400 · 含早
          </p>
          <button
            type="button"
            onClick={() => setNote('已复用 11 月 9 日条件。')}
          >
            复用
          </button>
        </div>
        <div className="history-row">
          <p>
            <strong>10 月 28 日 · 上海</strong>
            外滩 · 1 人 · ≤¥500
          </p>
          <button
            type="button"
            onClick={() => setNote('已复用 10 月 28 日条件。')}
          >
            复用
          </button>
        </div>
      </div>
      <div className="feat-demo__actions">
        <button
          type="button"
          className="btn btn--sm btn--ghost"
          onClick={() => {
            setPrefs([])
            setNote('已清空全部偏好与历史。')
          }}
        >
          一键清空我的数据
        </button>
        <span className="inline-note">{note}</span>
      </div>
    </>
  )
}

const STATION_SPECS = [
  {
    id: 'say',
    no: '01',
    title: '说需求',
    io: '自然语言 → 确认卡',
    moduleTitle: '意图解析与条件确认',
    lead: '直接说想法，把模糊需求变成可核对的条件卡。',
    rules: [
      '无需筛选语法，缺目的地或日期才追问',
      '条件齐全先出确认卡，确认后再查询',
      '内置商务差旅、亲子周末快捷模板',
    ],
    renderDemo: () => <ConfirmDemo />,
  },
  {
    id: 'collect',
    no: '02',
    title: '采集中',
    io: '公开信息 → 去重候选集',
    moduleTitle: '公开信息采集监控',
    lead: '仅采集平台公开信息，检索与去重全程透明。',
    rules: [
      '只读公开页面，不接触登录后内容',
      '进度实时可见，失败自动重试',
      '同条件短时复用，支持暂停续采',
    ],
    renderDemo: () => <CollectDemo />,
  },
  {
    id: 'score',
    no: '03',
    title: '六维打分',
    io: '权重可调 → 实时排名与雷达',
    moduleTitle: '六维评分实验台',
    lead: '先过滤硬约束，再按六维加权排序，右侧可直接拖滑块试算。',
    rules: [
      '覆盖价格、评分、位置、设施、情感、偏好六维',
      '综合得分 = Σ（权重 × 折算分）÷ Σ权重，自动归一化',
      '点选任意酒店查看六维雷达，零竞价广告干扰',
    ],
    wide: true,
    renderDemo: () => <ScoreLabDemo />,
  },
  {
    id: 'adjust',
    no: '04',
    title: '商量',
    io: '口语调优 → 即刻重排',
    moduleTitle: '多轮偏好调优',
    lead: '出榜后继续说，自动分辨「改权重」还是「改条件」。',
    rules: [
      '口语说「便宜点」「离地铁近」即刻响应',
      '仅改权重当场重排，改条件重新查询',
      '支持「换一批」无缝查看次优备选',
    ],
    renderDemo: () => <AdjustDemo />,
  },
  {
    id: 'remember',
    no: '05',
    title: '记住你',
    io: '偏好同步 → 随时清空',
    moduleTitle: '偏好与历史中心',
    lead: '自动记住常住偏好，登录即可跨设备同步，数据归你掌控。',
    rules: [
      '会话结束自动沉淀偏好，手动设置优先于自动识别',
      '登录后自动保存历史会话，支持随时回看与继续对话',
      '游客本地匿名隔离，登录跨设备同步，随时一键清空或注销',
    ],
    renderDemo: () => <PrefDemo />,
  },
]

function initialStationId() {
  const hash = window.location.hash.replace('#', '')
  return STATION_SPECS.some((s) => s.id === hash) ? hash : STATION_SPECS[0].id
}

export default function Features() {
  usePageTitle('产品功能')
  const [activeId, setActiveId] = useState(initialStationId)

  const activeIdx = Math.max(
    0,
    STATION_SPECS.findIndex((s) => s.id === activeId),
  )
  const current = STATION_SPECS[activeIdx]
  const prevStation = activeIdx > 0 ? STATION_SPECS[activeIdx - 1] : null
  const nextStation =
    activeIdx < STATION_SPECS.length - 1 ? STATION_SPECS[activeIdx + 1] : null

  const selectStation = (id) => {
    setActiveId(id)
    window.history.replaceState(null, '', `#${id}`)
  }

  return (
    <section className="features">
      <div className="feat-hero bg-grid-light">
        <div className="wrap">
          <div className="page-head" style={{ paddingBlock: 0 }}>
            <h1>
              <span>一站一站，</span>
              <span>看它怎么把关</span>
            </h1>
            <p className="lead">点击下方任意一站，直接动手体验对应模块。</p>
          </div>
        </div>
      </div>

      <nav className="anchor-nav" aria-label="五站功能切换">
        <div className="wrap feat-tabs" role="tablist">
          {STATION_SPECS.map((s) => (
            <button
              key={s.id}
              type="button"
              role="tab"
              aria-selected={activeId === s.id}
              className={`feat-tab${activeId === s.id ? ' is-active' : ''}`}
              onClick={() => selectStation(s.id)}
            >
              <span className="num">{s.no}</span>
              <span>{s.title}</span>
            </button>
          ))}
        </div>
      </nav>

      <div className="wrap features__body">
        <div className="feat-stage" role="tabpanel" key={current.id}>
          <div
            className={`feat-station${current.wide ? ' feat-station--wide' : ''}`}
          >
            <div className="feat-station__copy">
              <div className="feat-station__meta">
                <span className="tag tag--green">第 {current.no} 站 / 05</span>
                <span className="tag">{current.io}</span>
              </div>
              <h2>{current.title}</h2>
              <p className="lead">{current.lead}</p>
              <ul className="feat-station__rules">
                {current.rules.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>

              <div className="feat-stepper">
                {prevStation && (
                  <button
                    type="button"
                    className="btn btn--sm btn--ghost"
                    onClick={() => selectStation(prevStation.id)}
                  >
                    上一站：{prevStation.no} {prevStation.title}
                  </button>
                )}
                {nextStation && (
                  <button
                    type="button"
                    className="btn btn--sm"
                    onClick={() => selectStation(nextStation.id)}
                  >
                    下一站：{nextStation.no} {nextStation.title}
                    <IconArrowRight size={14} />
                  </button>
                )}
              </div>
            </div>

            <Screen title={current.moduleTitle}>{current.renderDemo()}</Screen>
          </div>
        </div>
      </div>
    </section>
  )
}
