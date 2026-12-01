import { BrandLogo } from "../brand/live-orb.tsx"

export function Logo({ className = "" }: { className?: string; inverse?: boolean }) {
  const size = className.includes("h-8") ? 32 : className.includes("h-9") ? 36 : 32
  return <BrandLogo size={size} interactive={false} className={className} />
}
