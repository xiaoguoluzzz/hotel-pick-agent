import { DIMENSIONS } from '../lib/score.js'

const CX = 170
const CY = 146
const R = 88

export default function Radar({ dims, caption }) {
  const angles = DIMENSIONS.map(
    (_, i) => -Math.PI / 2 + (i * 2 * Math.PI) / 6,
  )
  const pt = (i, r) => [
    CX + Math.cos(angles[i]) * r,
    CY + Math.sin(angles[i]) * r,
  ]
  const poly = (rFrac) =>
    angles.map((_, i) => pt(i, R * rFrac).join(',')).join(' ')

  const valuePoints = DIMENSIONS.map((d, i) =>
    pt(i, (R * Math.max(6, dims[d.key])) / 100).join(','),
  ).join(' ')

  return (
    <svg viewBox="0 0 340 300" role="img" aria-label={caption || '六维得分雷达图'}>
      {[0.25, 0.5, 0.75, 1].map((k) => (
        <polygon
          key={k}
          points={poly(k)}
          fill="none"
          stroke="var(--radar-grid, #D8E2DA)"
          strokeWidth="1"
        />
      ))}
      {angles.map((_, i) => {
        const [x, y] = pt(i, R)
        return (
          <line
            key={i}
            x1={CX}
            y1={CY}
            x2={x}
            y2={y}
            stroke="var(--radar-grid, #D8E2DA)"
            strokeWidth="1"
          />
        )
      })}
      <polygon
        points={valuePoints}
        fill="var(--radar-fill, rgba(14, 107, 82, 0.14))"
        stroke="var(--radar-stroke, #0E6B52)"
        strokeWidth="2.5"
        strokeLinejoin="round"
      />
      {DIMENSIONS.map((d, i) => {
        const [x, y] = pt(i, (R * Math.max(6, dims[d.key])) / 100)
        return (
          <circle
            key={d.key}
            cx={x}
            cy={y}
            r="3.8"
            fill="var(--radar-dot, #E8B40F)"
            stroke="var(--radar-dot-stroke, #1B1D1A)"
            strokeWidth="1.4"
          />
        )
      })}
      {DIMENSIONS.map((d, i) => {
        const [x, y] = pt(i, R + 24)
        const cos = Math.cos(angles[i])
        const anchor =
          Math.abs(cos) < 0.2 ? 'middle' : cos > 0 ? 'start' : 'end'
        return (
          <text
            key={d.key}
            x={x}
            y={y + 4}
            textAnchor={anchor}
            fontSize="12"
            fontWeight="600"
            fill="var(--radar-text, #22251F)"
          >
            {d.name}
            <tspan
              fill="var(--radar-val, #5C665E)"
              fontWeight="600"
              fontFamily="Barlow Condensed, sans-serif"
            >
              {' '}
              {dims[d.key]}
            </tspan>
          </text>
        )
      })}
    </svg>
  )
}
