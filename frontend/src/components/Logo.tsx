export function Logo({ className = "h-10 w-10" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 64 64" role="img" aria-label="SwachhaSetu bridge mark">
      <rect width="64" height="64" rx="14" fill="#075B43" />
      <path
        d="M8 40c8-14 14-14 24-6 10 8 16 8 24-6"
        fill="none"
        stroke="#DDF3E5"
        strokeWidth="4"
        strokeLinecap="round"
      />
      <path d="M10 46h44" fill="none" stroke="#0F766E" strokeWidth="3" strokeLinecap="round" />
      <circle cx="32" cy="22" r="4" fill="#D97706" />
    </svg>
  )
}
