/** Illustrative SVG fleet for SetuPulse. Not GPS tracking. */

const CAB = "#14353F"
const SAND = "#EADCC7"
const IVORY = "#F8F5EF"
const BRONZE = "#B18A50"
const INK = "#102126"
const SLATE = "#1B3037"

export const VEHICLE_ROUTES: {
  id: string
  kind: "tipper" | "compactor"
  d: string
  dur: string
  begin: string
  desktopOnly?: boolean
  trace: number
}[] = [
  {
    id: "tipper-l",
    kind: "tipper",
    trace: 1,
    dur: "32s",
    begin: "0s",
    d: "M178 470H300Q320 470 320 490V640Q320 660 340 660H612",
  },
  {
    id: "compactor-l",
    kind: "compactor",
    trace: 3,
    dur: "38s",
    begin: "-14s",
    d: "M156 640H200Q220 640 220 660V760Q220 780 240 780H560",
  },
  {
    id: "tipper-r",
    kind: "tipper",
    trace: 1,
    dur: "34s",
    begin: "-9s",
    desktopOnly: true,
    d: "M1262 470H1140Q1120 470 1120 490V640Q1120 660 1100 660H828",
  },
  {
    id: "compactor-r",
    kind: "compactor",
    trace: 3,
    dur: "41s",
    begin: "-22s",
    desktopOnly: true,
    d: "M1284 640H1240Q1220 640 1220 660V760Q1220 780 1200 780H880",
  },
]

export function MiniTipper() {
  return (
    <g className="mfl-mini mfl-mini--tipper" transform="translate(-16,-11)">
      <title>Illustration · auto-tipper</title>
      <ellipse cx="16" cy="18" rx="13" ry="2.2" fill={INK} opacity=".18" />
      <rect x="4" y="7" width="16" height="8" rx="1.4" fill={SAND} />
      <path d="M4 7h16v3H4z" fill={BRONZE} opacity=".55" />
      <rect x="20" y="8" width="9" height="7" rx="1.3" fill={CAB} />
      <path d="M22 9h5v3h-5z" fill={IVORY} opacity=".85" />
      <circle cx="9" cy="16" r="2.4" fill={SLATE} />
      <circle cx="9" cy="16" r="1.1" fill={SAND} />
      <circle cx="18" cy="16" r="2.4" fill={SLATE} />
      <circle cx="18" cy="16" r="1.1" fill={SAND} />
      <circle cx="27" cy="16" r="2.1" fill={SLATE} />
      <circle cx="27" cy="16" r="1" fill={SAND} />
    </g>
  )
}

export function MiniCompactor() {
  return (
    <g className="mfl-mini mfl-mini--compactor" transform="translate(-20,-12)">
      <title>Illustration · collection truck</title>
      <ellipse cx="20" cy="20" rx="17" ry="2.4" fill={INK} opacity=".2" />
      <path d="M2 8h22v10H6.5Q2 18 2 14Z" fill={SAND} />
      <rect x="2" y="12" width="22" height="2.2" fill={BRONZE} />
      <path d="M2 8h4v10H2z" fill={SLATE} />
      <rect x="24" y="9" width="12" height="9" rx="1.4" fill={CAB} />
      <path d="M26 10.2h8v3.4h-8z" fill={IVORY} opacity=".88" />
      <circle cx="9" cy="19" r="2.6" fill={SLATE} />
      <circle cx="9" cy="19" r="1.15" fill={SAND} />
      <circle cx="19" cy="19" r="2.6" fill={SLATE} />
      <circle cx="19" cy="19" r="1.15" fill={SAND} />
      <circle cx="31" cy="19" r="2.6" fill={SLATE} />
      <circle cx="31" cy="19" r="1.15" fill={SAND} />
    </g>
  )
}

export function CollectionTruck({ uid, pulse }: { uid: string; pulse: number }) {
  const p = uid + "-trk"
  return (
    <svg className="mfl-svg mfl-device-svg" viewBox="0 0 360 280" width={360} height={280} aria-hidden="true">
      <defs>
        <linearGradient id={p + "-sand"} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={IVORY} />
          <stop offset=".45" stopColor={SAND} />
          <stop offset="1" stopColor="#c9b898" />
        </linearGradient>
        <linearGradient id={p + "-cab"} x1="0" y1="0" x2=".8" y2="1">
          <stop offset="0" stopColor="#1d4a56" />
          <stop offset="1" stopColor={CAB} />
        </linearGradient>
        <linearGradient id={p + "-glass"} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".7" />
          <stop offset="1" stopColor={SAND} stopOpacity=".35" />
        </linearGradient>
        <linearGradient id={p + "-led"} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={BRONZE} stopOpacity="0" />
          <stop offset=".6" stopColor={BRONZE} stopOpacity=".95" />
          <stop offset="1" stopColor="#fff6e0" />
        </linearGradient>
        <filter id={p + "-blur"} x="-40%" y="-40%" width="180%" height="180%">
          <feGaussianBlur stdDeviation="6" />
        </filter>
      </defs>
      <ellipse cx="182" cy="246" rx="118" ry="16" fill={INK} opacity=".22" />
      <g transform="rotate(-8 180 150)">
        <g key={pulse} className="mfl-led">
          <circle cx="318" cy="148" r="18" fill={"url(#" + p + "-led)"} filter={"url(#" + p + "-blur)"} />
        </g>
        <path d="M48 168h196l18 28H62z" fill={SLATE} />
        <path d="M42 92h168l12 14H54z" fill="#d8c7ab" />
        <rect x="38" y="102" width="176" height="78" rx="10" fill={"url(#" + p + "-sand)"} />
        <rect x="38" y="138" width="176" height="10" fill={BRONZE} />
        <path d="M38 102h22v78H46Q38 180 38 168Z" fill={SLATE} />
        <path d="M48 108c0-10 8-16 18-16h12v20H48z" fill={CAB} />
        <rect x="214" y="108" width="92" height="72" rx="12" fill={"url(#" + p + "-cab)"} />
        <path d="M226 118h68l10 22H226z" fill={"url(#" + p + "-glass)"} />
        <rect x="222" y="154" width="76" height="8" rx="2" fill={BRONZE} opacity=".85" />
        <circle cx="292" cy="164" r="4" fill="#CDBA96" />
        <g fill={SLATE}>
          <circle cx="78" cy="192" r="22" />
          <circle cx="148" cy="192" r="22" />
          <circle cx="258" cy="192" r="22" />
        </g>
        <g fill={SAND}>
          <circle cx="78" cy="192" r="9" />
          <circle cx="148" cy="192" r="9" />
          <circle cx="258" cy="192" r="9" />
        </g>
        <rect x="300" y="168" width="10" height="8" rx="2" fill={BRONZE} />
      </g>
    </svg>
  )
}
