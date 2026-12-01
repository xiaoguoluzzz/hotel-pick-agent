const S = ({ children, size = 20 }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    {children}
  </svg>
)

export const IconCheck = ({ size }) => (
  <S size={size}>
    <path d="M4 12.5 9.5 18 20 6.5" />
  </S>
)

export const IconPart = ({ size }) => (
  <S size={size}>
    <path d="M12 5 20 19H4L12 5z" />
  </S>
)

export const IconDash = ({ size }) => (
  <S size={size}>
    <path d="M5 12h14" />
  </S>
)

export const IconPrice = ({ size }) => (
  <S size={size}>
    <path d="M7 5.5 12 12l5-6.5M7 12.5h10M7 16.5h10M12 12.5V19" />
  </S>
)

export const IconStar = ({ size }) => (
  <S size={size}>
    <path d="m12 4 2.4 4.9 5.4.8-3.9 3.8.9 5.4-4.8-2.5-4.8 2.5.9-5.4L4.2 9.7l5.4-.8L12 4z" />
  </S>
)

export const IconPin = ({ size }) => (
  <S size={size}>
    <path d="M12 21s-6.5-5.6-6.5-10.4A6.5 6.5 0 0 1 18.5 10.6C18.5 15.4 12 21 12 21z" />
    <circle cx="12" cy="10.5" r="2.3" />
  </S>
)

export const IconBed = ({ size }) => (
  <S size={size}>
    <path d="M4 18v-8M4 14h16v4M20 18v-5a2 2 0 0 0-2-2h-7v5" />
    <circle cx="7.5" cy="11" r="1.6" />
  </S>
)

export const IconQuote = ({ size }) => (
  <S size={size}>
    <path d="M5 6h14v9H9l-4 4V6z" />
    <path d="M9 10h6M9 13h4" />
  </S>
)

export const IconSliders = ({ size }) => (
  <S size={size}>
    <path d="M5 7h9M18 7h1M5 17h3M12 17h7" />
    <circle cx="16" cy="7" r="2" />
    <circle cx="10" cy="17" r="2" />
  </S>
)

export const IconChat = ({ size }) => (
  <S size={size}>
    <path d="M4 5h16v11H10l-6 4V5z" />
    <path d="M8 9h8M8 12h5" />
  </S>
)

export const IconChart = ({ size }) => (
  <S size={size}>
    <path d="M5 20V4M5 20h15" />
    <path d="M9 16v-5M13 16V7M17 16v-3" />
  </S>
)

export const IconLock = ({ size }) => (
  <S size={size}>
    <rect x="5" y="10.5" width="14" height="9" rx="2" />
    <path d="M8 10.5V8a4 4 0 0 1 8 0v2.5M12 14v2.5" />
  </S>
)

export const IconEye = ({ size }) => (
  <S size={size}>
    <path d="M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z" />
    <circle cx="12" cy="12" r="2.6" />
  </S>
)

export const IconArrowRight = ({ size }) => (
  <S size={size}>
    <path d="M4 12h15M14 6.5 20.5 12 14 17.5" />
  </S>
)

export const IconMail = ({ size }) => (
  <S size={size}>
    <rect x="4" y="6" width="16" height="12" rx="2" />
    <path d="m4.5 7.5 7.5 5.5 7.5-5.5" />
  </S>
)

export const IconShield = ({ size }) => (
  <S size={size}>
    <path d="M12 3.5 19 6v5.5c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-2.5z" />
    <path d="m9 11.5 2 2 4-4" />
  </S>
)

export const IconSearch = ({ size }) => (
  <S size={size}>
    <circle cx="11" cy="11" r="6.5" />
    <path d="m16 16 4.5 4.5" />
  </S>
)

export const IconEdit = ({ size }) => (
  <S size={size}>
    <path d="M4 20h4l10.5-10.5a2 2 0 0 0-2.8-2.8L5.2 17.2 4 20z" />
    <path d="m13.5 6.5 4 4" />
  </S>
)

export const IconScale = ({ size }) => (
  <S size={size}>
    <path d="M12 4v16M6 20h12M5 8h14" />
    <path d="m6 8-2.5 5h5L6 8zm12 0-2.5 5h5L18 8z" />
  </S>
)

export const IconCompare = ({ size }) => (
  <S size={size}>
    <rect x="3.5" y="5" width="7" height="14" rx="1.5" />
    <rect x="13.5" y="5" width="7" height="14" rx="1.5" />
  </S>
)

export const IconBookmark = ({ size }) => (
  <S size={size}>
    <path d="M6.5 4.5h11v15l-5.5-3.6-5.5 3.6v-15z" />
  </S>
)

export const IconAlert = ({ size }) => (
  <S size={size}>
    <path d="M12 4 21 19.5H3L12 4z" />
    <path d="M12 10v4.5M12 17.2v.3" />
  </S>
)

export const IconSpark = ({ size }) => (
  <S size={size}>
    <path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.8 5.8l2.6 2.6M15.6 15.6l2.6 2.6M18.2 5.8l-2.6 2.6M8.4 15.6l-2.6 2.6" />
  </S>
)

export const IconClose = ({ size }) => (
  <S size={size}>
    <path d="M6 6 18 18M18 6 6 18" />
  </S>
)

export const IconClock = ({ size }) => (
  <S size={size}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M12 7.5V12l3 2" />
  </S>
)

export const IconDownload = ({ size }) => (
  <S size={size}>
    <path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19h14" />
  </S>
)

export const IconRefresh = ({ size }) => (
  <S size={size}>
    <path d="M20 11a8 8 0 1 0 2 5.3M20 4v7h-7" />
  </S>
)

export const IconKey = ({ size }) => (
  <S size={size}>
    <circle cx="8" cy="15" r="4" />
    <path d="m10.8 12.2 8.7-8.7M16 6.5l2.5 2.5" />
  </S>
)
