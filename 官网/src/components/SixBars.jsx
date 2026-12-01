import { DIMENSIONS } from '../lib/score.js'

export default function SixBars({ dims }) {
  const label = DIMENSIONS.map((d) => `${d.name} ${dims[d.key]} 分`).join('，')
  return (
    <div className="bars" role="img" aria-label={`六维得分：${label}`}>
      {DIMENSIONS.map((d) => (
        <div className="bar-row" key={d.key}>
          <span className="bar-row__label">{d.name}</span>
          <span className="bar-track">
            <span
              className="bar-fill"
              style={{ width: `${Math.max(2, dims[d.key])}%` }}
            />
          </span>
          <span className="bar-row__val">{dims[d.key]}</span>
        </div>
      ))}
    </div>
  )
}
