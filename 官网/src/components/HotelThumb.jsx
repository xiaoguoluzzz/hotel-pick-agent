const CITY_COLORS = {
  杭州: { bg: '#DDEBE2', build: '#0E6B52', accent: '#E8B40F' },
  上海: { bg: '#DEE9F4', build: '#1F5FA8', accent: '#E8B40F' },
  北京: { bg: '#EAE6DC', build: '#2B2E29', accent: '#E8B40F' },
  成都: { bg: '#E2ECE4', build: '#2E7D5B', accent: '#E8B40F' },
  广州: { bg: '#E1EAF0', build: '#155780', accent: '#E8B40F' },
}

function hashId(id = '') {
  let h = 0
  for (let i = 0; i < id.length; i += 1) {
    h = (h * 31 + id.charCodeAt(i)) % 997
  }
  return h
}

// 统一的插画式酒店缩略图：同一城市同一配色，同一酒店固定变体
export default function HotelThumb({ hotel, className = '' }) {
  const c = CITY_COLORS[hotel?.city] || CITY_COLORS['杭州']
  const seed = hashId(hotel?.id)
  const rows = 2 + (seed % 2)
  const cols = 4
  const win = []
  for (let r = 0; r < rows; r += 1) {
    for (let k = 0; k < cols; k += 1) {
      win.push(
        <rect
          key={`${r}-${k}`}
          x={43 + k * 13}
          y={52 + r * 13}
          width="8"
          height="7"
          rx="1"
          fill="#FFFFFF"
          opacity={0.92}
        />,
      )
    }
  }
  const awningStripe = seed % 2 === 0

  return (
    <span className={`thumb ${className}`.trim()} aria-hidden="true">
      <svg viewBox="0 0 160 110" preserveAspectRatio="xMidYMid slice">
        <rect width="160" height="110" fill={c.bg} />
        <circle cx="128" cy="24" r="12" fill={c.accent} opacity="0.9" />
        <rect x="26" y="95" width="110" height="3" rx="1.5" fill={c.build} opacity="0.22" />
        <rect x="34" y="28" width="78" height="67" rx="6" fill={c.build} />
        <rect x="34" y="36" width="78" height="6" fill={c.accent} />
        <rect x="40" y="36" width="10" height="6" fill="#FFFFFF" opacity="0.85" />
        <rect x="96" y="36" width="10" height="6" fill="#FFFFFF" opacity="0.85" />
        {win}
        <rect x="63" y="80" width="18" height="15" rx="2" fill="#FFFFFF" opacity="0.92" />
        <rect x="55" y="74" width="34" height="5" rx="2" fill={awningStripe ? c.accent : '#FFFFFF'} opacity="0.95" />
        <circle cx="132" cy="78" r="14" fill={c.build} opacity="0.18" />
        <rect x="130" y="88" width="4" height="10" rx="1.5" fill={c.build} opacity="0.28" />
      </svg>
    </span>
  )
}
