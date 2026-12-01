import SixBars from './SixBars.jsx'

// 数据来源分级标签（与后端 sourceLevel 对应）
const SOURCE_LABELS = {
  L1: '携程实采',
  L2: '价格快照',
  L3: '计算',
  L4: '示例数据',
}

export default function RecommendCard({ hotel, rank, reason, showBars = true }) {
  return (
    <article className="rec-card">
      <div className="rec-card__top">
        <div className="rec-card__head">
          <div className="rec-card__badges">
            {rank && <span className="rec-card__rank">TOP {rank} · 综合推荐</span>}
            {hotel.star > 0 && <span className="tag tag--blue">{hotel.star} 星</span>}
          </div>
          <div className="rec-card__name">{hotel.name}</div>
        </div>
        <span className="score-plate">{hotel.score.toFixed(1)}</span>
      </div>

      <div className="rec-card__meta">
        <span>
          ¥<b className="num">{hotel.price}</b>/晚
        </span>
        <span>
          评分 <b>{hotel.rating.toFixed(1)}</b>
        </span>
        <span>
          距地铁 <b className="num">{hotel.distMetro}</b> m
        </span>
        <span>
          {hotel.city} · {hotel.area}
        </span>
      </div>

      {showBars && <SixBars dims={hotel.dims} />}
      {reason && <p className="rec-card__reason">{reason}</p>}

      {hotel.checks && hotel.checks.length > 0 && (
        <div className="rec-card__checks" aria-label="条件核对">
          {hotel.checks.map((c) => (
            <span
              key={c.label}
              className={c.ok ? 'check check--ok' : 'check check--bad'}
            >
              {c.ok ? '✓' : '✗'} {c.label}
            </span>
          ))}
        </div>
      )}

      <div className="rec-card__tags">
        {hotel.facilities.map((f) => (
          <span className="tag" key={f}>
            {f}
          </span>
        ))}
        <span className="tag tag--green">
          {SOURCE_LABELS[hotel.sourceLevel] || '示例数据'}
        </span>
        {hotel.sourceUrl && (
          <a
            className="tag"
            href={hotel.sourceUrl}
            target="_blank"
            rel="noreferrer"
          >
            查看来源
          </a>
        )}
      </div>
    </article>
  )
}
