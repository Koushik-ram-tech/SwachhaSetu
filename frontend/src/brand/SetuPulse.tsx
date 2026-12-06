import { useEffect, useRef, useState } from "react"
import type { PointerEvent } from "react"
import "./setu-pulse.css"

const NODES = [
  { id: "citizens", label: "Citizens", x: 210, y: 62, icon: "people", copy: "Report waste with a photo and a pin." },
  { id: "fleet", label: "Fleet", x: 350, y: 210, icon: "truck", copy: "Drivers collect in the shortest order." },
  { id: "supervisors", label: "Supervisors", x: 210, y: 352, icon: "check", copy: "Accept, assign and approve each cleanup." },
  { id: "workforce", label: "Workforce", x: 70, y: 210, icon: "crew", copy: "Workers clean and upload an after photo." },
] as const

const C = { x: 210, y: 210 }

function link(x: number, y: number) {
  const horizontal = Math.abs(x - C.x) > Math.abs(y - C.y)
  const mx = C.x + (x - C.x) * 0.55
  const my = C.y + (y - C.y) * 0.55
  return `M${C.x} ${C.y} L${horizontal ? mx : C.x} ${horizontal ? C.y : my} L${x} ${y}`
}

/** Four roles connected around the bridge. Hover or tap a node to see what that role does. */
export function SetuPulse({ caption = true, className = "" }: { caption?: boolean; className?: string }) {
  const root = useRef<HTMLElement | null>(null)
  const [hot, setHot] = useState<string | null>(null)
  const [active, setActive] = useState<string | null>(null)
  const shown = NODES.find((node) => node.id === (hot ?? active))

  useEffect(() => {
    const node = root.current
    if (!node || typeof IntersectionObserver === "undefined") return
    const observer = new IntersectionObserver(([entry]) => node.toggleAttribute("data-paused", !entry?.isIntersecting))
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  function move(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType === "touch" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return
    const box = event.currentTarget.getBoundingClientRect()
    const x = (event.clientX - box.left) / box.width - 0.5
    const y = (event.clientY - box.top) / box.height - 0.5
    event.currentTarget.style.setProperty("--px", x.toFixed(3))
    event.currentTarget.style.setProperty("--py", y.toFixed(3))
  }

  return (
    <figure className={`setu-pulse m-0 ${className}`} ref={root}>
      <div
        className="relative mx-auto aspect-square w-full max-w-[26rem]"
        onPointerMove={move}
        onPointerLeave={(event) => {
          event.currentTarget.style.setProperty("--px", "0")
          event.currentTarget.style.setProperty("--py", "0")
          setHot(null)
        }}
      >
        <svg className="setu-stage h-full w-full" viewBox="0 0 420 420" role="img" aria-label="SetuPulse: citizens, workforce, fleet and supervisors connected around one bridge.">
          <g fill="none" stroke="currentColor" strokeOpacity="0.14">
            <circle cx="210" cy="210" r="96" />
            <circle cx="210" cy="210" r="140" />
            <circle className="setu-orbit" cx="210" cy="210" r="118" strokeDasharray="2 10" strokeOpacity="0.35" />
          </g>
          {NODES.map((node) => (
            <path key={`${node.id}-t`} d={link(node.x, node.y)} fill="none" stroke="currentColor" strokeOpacity="0.25" strokeWidth="1.2" />
          ))}
          {NODES.map((node) => (
            <path key={`${node.id}-f`} className="setu-flow" d={link(node.x, node.y)} fill="none" stroke="var(--pulse-gold)" strokeWidth="1.5" strokeLinecap="round" />
          ))}
          {NODES.map((node, index) => (
            <circle key={`${node.id}-s`} className="setu-signal" r="3.2" fill="var(--pulse-gold)" style={{ offsetPath: `path('${link(node.x, node.y)}')`, animationDelay: `${index * 0.6}s` }} />
          ))}
          <g className="setu-core">
            <circle className="setu-halo" cx="210" cy="210" r="70" fill="var(--pulse-gold)" opacity="0.12" />
            <circle cx="210" cy="210" r="60" fill="url(#setu-core-fill)" />
            <circle cx="210" cy="210" r="60" fill="none" stroke="var(--pulse-gold)" strokeOpacity="0.6" strokeWidth="1.2" />
            <path d="M188 190c9-7 35-7 44 0" fill="none" stroke="var(--pulse-gold)" strokeWidth="4" strokeLinecap="round" />
            <path d="M180 226c6-30 54-30 60 0" fill="none" stroke="#14353F" strokeWidth="5.5" strokeLinecap="round" />
            <path d="M190 210v24M230 210v24" stroke="#14353F" strokeWidth="5.5" strokeLinecap="round" />
          </g>
          <defs>
            <radialGradient id="setu-core-fill" cx="38%" cy="30%" r="80%">
              <stop offset="0" stopColor="#ffffff" />
              <stop offset="0.6" stopColor="#f3ead8" />
              <stop offset="1" stopColor="#dcc9a4" />
            </radialGradient>
          </defs>
          {NODES.map((node) => {
            const on = hot === node.id || active === node.id
            return (
              <g
                key={node.id}
                className="setu-node"
                data-on={on}
                tabIndex={0}
                role="button"
                aria-pressed={active === node.id}
                aria-label={`${node.label}. ${node.copy}`}
                onPointerEnter={() => setHot(node.id)}
                onPointerLeave={() => setHot(null)}
                onFocus={() => setHot(node.id)}
                onBlur={() => setHot(null)}
                onClick={() => setActive((current) => (current === node.id ? null : node.id))}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault()
                    setActive((current) => (current === node.id ? null : node.id))
                  }
                }}
              >
                <circle className="setu-ripple" cx={node.x} cy={node.y} r="24" fill="none" stroke="var(--pulse-gold)" style={{ transformOrigin: `${node.x}px ${node.y}px` }} />
                <circle className="setu-disc" cx={node.x} cy={node.y} r="24" />
                <NodeIcon name={node.icon} x={node.x} y={node.y} />
                <text x={node.x} y={node.id === "citizens" ? node.y - 36 : node.y + 44} textAnchor="middle" fill="currentColor" fontSize="14" fontWeight="700">
                  {node.label}
                </text>
              </g>
            )
          })}
        </svg>
      </div>
      {caption ? (
        <figcaption className="mt-2 grid justify-items-center gap-1 text-center">
          <p className="flex items-center gap-3 text-lg font-extrabold tracking-tight">
            <span className="h-px w-8 bg-current opacity-40" aria-hidden="true" />
            SetuPulse
            <span className="h-px w-8 bg-current opacity-40" aria-hidden="true" />
          </p>
          <p className="min-h-[1.5em] text-sm opacity-75" aria-live="polite">
            {shown ? (
              <>
                <b>{shown.label}:</b> {shown.copy}
              </>
            ) : (
              "Connected people. Coordinated cleanups."
            )}
          </p>
        </figcaption>
      ) : null}
    </figure>
  )
}

function NodeIcon({ name, x, y }: { name: string; x: number; y: number }) {
  const common = { fill: "none", stroke: "var(--pulse-ink)", strokeWidth: 1.6, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, transform: `translate(${x - 10} ${y - 10})` }
  if (name === "people")
    return (
      <g {...common}>
        <circle cx="7" cy="6" r="2.4" />
        <circle cx="14" cy="7" r="2" />
        <path d="M2.5 16c.4-2.6 2.1-3.8 4.5-3.8s4.1 1.2 4.5 3.8M12 16c.3-1.9 1.3-2.8 2.7-2.8 1.3 0 2.3.8 2.7 2.6" />
      </g>
    )
  if (name === "crew")
    return (
      <g {...common}>
        <path d="M4 10c.3-3.4 2.5-5.6 6-5.6s5.7 2.2 6 5.6M3 10h14M7.5 16v-3.4h5V16" />
      </g>
    )
  if (name === "truck")
    return (
      <g {...common}>
        <path d="M2 13V7h8v6M10 9.5h3.5l2.5 3.5h1.5v2H2" />
        <circle cx="5.5" cy="15" r="1.3" />
        <circle cx="14" cy="15" r="1.3" />
      </g>
    )
  return (
    <g {...common}>
      <path d="M4 10.5l4 4 8-8.5" />
    </g>
  )
}
