import { useMemo, useState } from 'react'
import Radar from '../components/Radar.jsx'
import {
  IconPrice,
  IconStar,
  IconPin,
  IconBed,
  IconQuote,
  IconSliders,
} from '../components/Icons.jsx'
import { usePageTitle } from '../lib/usePageTitle.js'
import { HOTELS } from '../data/hotels.js'
import {
  DIMENSIONS,
  DEFAULT_WEIGHTS,
  DIM_COLORS,
  WEIGHT_PRESETS,
  scoreHotels,
} from '../lib/score.js'

const DIM_ICONS = {
  price: <IconPrice size={20} />,
  rating: <IconStar size={20} />,
  location: <IconPin size={20} />,
  facility: <IconBed size={20} />,
  sentiment: <IconQuote size={20} />,
  pref: <IconSliders size={20} />,
}

function weightsEqual(a, b) {
  return DIMENSIONS.every((d) => a[d.key] === b[d.key])
}

export default function Scoring() {
  usePageTitle('六维评分')

  const pool = useMemo(() => HOTELS.filter((h) => h.city === '杭州'), [])
  const [weights, setWeights] = useState({ ...DEFAULT_WEIGHTS })
  const [selectedId, setSelectedId] = useState(null)

  const baseRankMap = useMemo(() => {
    const base = scoreHotels(pool, DEFAULT_WEIGHTS)
    return Object.fromEntries(base.map((h, idx) => [h.id, idx]))
  }, [pool])

  const ranked = useMemo(() => scoreHotels(pool, weights), [pool, weights])
  const selected = ranked.find((h) => h.id === selectedId) || ranked[0]
  const wSum = DIMENSIONS.reduce((acc, d) => acc + weights[d.key], 0)
  const defaultSum = DIMENSIONS.reduce(
    (acc, d) => acc + DEFAULT_WEIGHTS[d.key],
    0,
  )

  const activePreset =
    WEIGHT_PRESETS.find((p) => weightsEqual(p.weights, weights))?.id || null
  const isDefault = weightsEqual(weights, DEFAULT_WEIGHTS)

  const shares = DIMENSIONS.map((d) => ({
    key: d.key,
    name: d.name,
    value: weights[d.key] * selected.dims[d.key],
  }))
  const shareTotal = shares.reduce((acc, s) => acc + s.value, 0) || 1

  const setWeight = (key, value) => {
    setWeights((w) => ({ ...w, [key]: Number(value) }))
  }

  return (
    <>
      <section className="scoring-banner bg-grid-dark">
        <div className="wrap scoring-banner__grid">
          <div>
            <h1>
              <span>六个维度，</span>
              <span>当面算给你看</span>
            </h1>
            <p className="lead">
              「为什么推荐这一家」不该是黑盒。价格、评分、位置、设施、点评情感、偏好匹配——六个维度各自折算、各自加权，权重你也能亲手改。示例数据：杭州 8 家酒店。
            </p>
          </div>
          <div className="formula-card" aria-label="公开加权评分模型说明">
            <div className="formula-card__head">
              <span>公开评分公式</span>
              <span className="num">0–100 归一化</span>
            </div>
            <p className="formula-card__eq">
              综合得分 = Σ（权重 × 维度折算分）÷ Σ权重
            </p>
            <div className="formula-card__meta">
              <span>先过滤硬约束（价格 / 星级 / 设施）</span>
              <span>零竞价排名加权</span>
            </div>
          </div>
        </div>
      </section>

      <div className="wrap">
        <div className="dim-grid">
          {DIMENSIONS.map((d) => (
            <article className="dim-card" key={d.key}>
              <div className="dim-card__top">
                <span className="dim-card__icon">{DIM_ICONS[d.key]}</span>
                <h3>{d.name}</h3>
              </div>
              <p>{d.desc}</p>
              <div className="dim-card__weight">
                <span>默认权重</span>
                <span className="bar-track">
                  <span
                    className="bar-fill"
                    style={{
                      width: `${Math.round(
                        (DEFAULT_WEIGHTS[d.key] / defaultSum) * 100,
                      )}%`,
                      background: DIM_COLORS[d.key],
                    }}
                  />
                </span>
                <span className="num">
                  {Math.round((DEFAULT_WEIGHTS[d.key] / defaultSum) * 100)}%
                </span>
              </div>
            </article>
          ))}
        </div>

        <section className="playground" id="lab">
          <div className="sec-head">
            <h2>拖一拖，看排名怎么变</h2>
            <p className="lead">
              权重合计会由系统自动折算，不必凑成 100。点排名里的任意一家，下方看它的六维雷达、评分构成与原始指标。
            </p>
          </div>

          <div className="playground__grid">
            <div className="weights-panel">
              <div className="weights-panel__head">
                <span className="weights-panel__title">权重配置</span>
                {!isDefault && (
                  <button
                    type="button"
                    className="btn-link"
                    onClick={() => setWeights({ ...DEFAULT_WEIGHTS })}
                  >
                    恢复默认
                  </button>
                )}
              </div>

              <div className="preset-row" role="group" aria-label="权重预设方案">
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

              <div className="sliders">
                {DIMENSIONS.map((d) => (
                  <div className="slider-row" key={d.key}>
                    <label htmlFor={`w-${d.key}`}>
                      <span
                        className="slider-row__dot"
                        style={{ background: DIM_COLORS[d.key] }}
                        aria-hidden="true"
                      />
                      {d.name}
                    </label>
                    <input
                      id={`w-${d.key}`}
                      type="range"
                      min="0"
                      max="60"
                      step="5"
                      value={weights[d.key]}
                      onChange={(e) => setWeight(d.key, e.target.value)}
                    />
                    <output htmlFor={`w-${d.key}`}>{weights[d.key]}</output>
                  </div>
                ))}
              </div>

              <p className="small weights-panel__foot">
                当前权重合计 {wSum}，综合得分按比例折算
                {wSum === 0 ? '（全为 0 时按等权处理）' : ''}。
                {!isDefault && ' 右侧名次变化相对默认权重实时标出。'}
              </p>
            </div>

            <div>
              <div className="rank-list" role="list" aria-label="实时排名">
                {ranked.map((h, i) => {
                  const delta = baseRankMap[h.id] - i
                  return (
                    <button
                      type="button"
                      role="listitem"
                      className={`rank-item${selected.id === h.id ? ' is-active' : ''}`}
                      key={h.id}
                      onClick={() => setSelectedId(h.id)}
                      aria-pressed={selected.id === h.id}
                    >
                      <span className="rank-item__pos">
                        <span className="rank-item__no">
                          {String(i + 1).padStart(2, '0')}
                        </span>
                        {!isDefault && delta !== 0 && (
                          <span
                            className={`rank-delta ${
                              delta > 0 ? 'rank-delta--up' : 'rank-delta--down'
                            }`}
                            aria-label={
                              delta > 0 ? `上升 ${delta} 名` : `下降 ${-delta} 名`
                            }
                          >
                            {delta > 0 ? `↑${delta}` : `↓${-delta}`}
                          </span>
                        )}
                      </span>
                      <span>
                        <span className="rank-item__name-row">
                          <span className="rank-item__name">{h.name}</span>
                          <span className="tag">{h.area}</span>
                        </span>
                        <span className="rank-item__meta">
                          ¥{h.price}/晚 · 评分 {h.rating.toFixed(1)} · 距地铁{' '}
                          {h.distMetro} m · {h.star} 星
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
            </div>
          </div>

          <div className="detail-grid">
            <figure className="radar-box">
              <Radar
                dims={selected.dims}
                caption={`${selected.name} 的六维雷达图`}
              />
              <figcaption>{selected.name} · 六维雷达（0–100 折算）</figcaption>
            </figure>
            <div className="detail-panel">
              <div className="detail-head">
                <h3>{selected.name}</h3>
                <span className="num">{selected.score.toFixed(1)} 分</span>
              </div>

              <div className="compose" aria-label="评分构成">
                <div className="compose__bar">
                  {shares.map((s) => (
                    <span
                      key={s.key}
                      className="compose__seg"
                      style={{
                        width: `${(s.value / shareTotal) * 100}%`,
                        background: DIM_COLORS[s.key],
                      }}
                    />
                  ))}
                </div>
                <div className="compose__legend">
                  {shares.map((s) => (
                    <span key={s.key}>
                      <span
                        className="compose__dot"
                        style={{ background: DIM_COLORS[s.key] }}
                      />
                      {s.name}
                    </span>
                  ))}
                </div>
                <p className="compose__note">
                  综合得分 = Σ（权重 × 维度折算分）÷
                  Σ权重。色条长度即该维度对总分的贡献。折算在本批候选内进行，换一批候选分数可能变化。
                </p>
              </div>

              <table className="detail-table">
                <tbody>
                  <tr>
                    <th>价格</th>
                    <td className="num">¥{selected.price}/晚</td>
                    <td>折算 {selected.dims.price}</td>
                  </tr>
                  <tr>
                    <th>综合评分</th>
                    <td className="num">{selected.rating.toFixed(1)}</td>
                    <td>折算 {selected.dims.rating}</td>
                  </tr>
                  <tr>
                    <th>位置</th>
                    <td className="num">距地铁 {selected.distMetro} m</td>
                    <td>折算 {selected.dims.location}</td>
                  </tr>
                  <tr>
                    <th>设施匹配</th>
                    <td className="num">{selected.facilityFit} 分</td>
                    <td>折算 {selected.dims.facility}</td>
                  </tr>
                  <tr>
                    <th>点评情感</th>
                    <td className="num">{selected.sentiment} 分</td>
                    <td>折算 {selected.dims.sentiment}</td>
                  </tr>
                  <tr>
                    <th>偏好匹配</th>
                    <td className="num">{selected.prefMatch} 分</td>
                    <td>折算 {selected.dims.pref}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </section>
      </div>
    </>
  )
}
