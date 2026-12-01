import { useMemo, useState } from 'react'
import { HOTELS } from '../data/hotels.js'
import { scoreHotels, DEFAULT_WEIGHTS } from '../lib/score.js'

const SCENARIOS = [
  {
    id: 'westlake',
    label: '西湖周末 · 杭州',
    city: '杭州',
    maxPrice: 400,
    weights: DEFAULT_WEIGHTS,
    query: '下周三到周五，杭州西湖附近，两个人，预算 400 以内，要含早餐。',
    reply: '条件已确认：杭州 · 西湖附近，2 人，≤¥400/晚，含早餐。从 39 家候选中为你筛出 Top 3：',
    chips: ['2 人', '下周三 – 周五', '≤¥400/晚', '含早餐'],
    poolCount: 39,
  },
  {
    id: 'biz',
    label: '商务出差 · 上海',
    city: '上海',
    maxPrice: 500,
    weights: { price: 15, rating: 20, location: 38, facility: 10, sentiment: 10, pref: 7 },
    query: '明天上海出差住两晚，外滩或静安一带，离地铁近点，预算 500 内。',
    reply: '已按「通勤优先」上调位置权重：上海 · 外滩/静安，1 人，≤¥500/晚，从 44 家候选中筛出 Top 3：',
    chips: ['1 人', '明晚起住 2 晚', '≤¥500/晚', '位置权重 +18'],
    poolCount: 44,
  },
  {
    id: 'family',
    label: '亲子度假 · 成都',
    city: '成都',
    maxPrice: 500,
    weights: { price: 12, rating: 26, location: 14, facility: 22, sentiment: 16, pref: 10 },
    query: '周末带娃去成都玩两天，预算 500 左右，优先设施齐全、口碑好的酒店。',
    reply: '已按「品质与设施优先」加权：成都，亲子出行，≤¥500/晚，从 36 家候选中筛出 Top 3：',
    chips: ['亲子 3 人', '本周末', '≤¥500/晚', '品质与设施优先'],
    poolCount: 36,
  },
]

// 首屏右侧：可切换真实出行场景的产品结果窗
export default function HeroPanel() {
  const [activeId, setActiveId] = useState(SCENARIOS[0].id)
  const scenario = SCENARIOS.find((s) => s.id === activeId) || SCENARIOS[0]

  const top3 = useMemo(() => {
    const cityPool = HOTELS.filter(
      (h) => h.city === scenario.city && h.price <= scenario.maxPrice,
    )
    return scoreHotels(cityPool, scenario.weights).slice(0, 3)
  }, [scenario])

  return (
    <div className="hero-panel" aria-label="推荐结果示例">
      <div className="hero-panel__head">
        <span className="screen__title">
          <span className="screen__dot" aria-hidden="true" />
          一句话行程 · 智能选店工作台
        </span>
        <span className="tag tag--green">已完成</span>
      </div>

      <div className="hero-panel__tabs" role="tablist" aria-label="切换示例场景">
        {SCENARIOS.map((s) => (
          <button
            key={s.id}
            type="button"
            role="tab"
            aria-selected={s.id === scenario.id}
            className={`hero-panel__tab${s.id === scenario.id ? ' is-active' : ''}`}
            onClick={() => setActiveId(s.id)}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div className="hero-panel__body">
        <p className="hero-panel__query">{scenario.query}</p>
        <p className="hero-panel__reply">{scenario.reply}</p>
        <div className="hero-panel__confirm">
          {scenario.chips.map((c) => (
            <span className="tag" key={c}>
              {c}
            </span>
          ))}
        </div>
        <div className="hero-panel__label">
          <span>六维加权推荐清单</span>
          <span className="num">{scenario.poolCount} 家候选 → Top 3</span>
        </div>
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
                  <span>{h.star} 星</span>
                </span>
              </span>
              <span className={`score-plate${i > 0 ? ' score-plate--soft' : ''}`}>
                {h.score.toFixed(1)}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="hero-panel__foot">
        只做推荐，预订与支付在平台完成 · 示例数据
      </div>
    </div>
  )
}
