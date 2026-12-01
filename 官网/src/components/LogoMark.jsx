export default function LogoMark({ size = 34 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      role="img"
      aria-label="酒店优选智能体"
    >
      <rect width="32" height="32" rx="7" fill="#0E6B52" />
      <rect x="5.5" y="6.5" width="21" height="4" rx="2" fill="#E8B40F" />
      <path
        d="M8.5 22.5v-6.2c0-.9.7-1.6 1.6-1.6h11.8c.9 0 1.6.7 1.6 1.6v6.2"
        stroke="#FFFFFF"
        strokeWidth="2.1"
        fill="none"
        strokeLinecap="round"
      />
      <path d="M8.5 20.5h15" stroke="#FFFFFF" strokeWidth="2.1" strokeLinecap="round" />
      <path d="M8.5 22.5v2.4M23.5 22.5v2.4" stroke="#FFFFFF" strokeWidth="2.1" strokeLinecap="round" />
      <rect x="11" y="14.8" width="5.2" height="3.1" rx="1.3" fill="#FFFFFF" />
    </svg>
  )
}
