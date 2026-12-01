import { useEffect, useRef, useState } from "react"
import type { KeyboardEvent, PointerEvent } from "react"

const nodes = [
  { id: "citizens", label: "Citizens", x: 210, y: 62, icon: "people" },
  { id: "fleet", label: "Fleet", x: 330, y: 210, icon: "truck" },
  { id: "facilities", label: "Facilities", x: 210, y: 348, icon: "building" },
  { id: "workforce", label: "Workforce", x: 90, y: 210, icon: "crew" },
] as const

const center = { x: 210, y: 210 }

export function SetuPulse() {
  const root = useRef<HTMLElement | null>(null)
  const [active, setActive] = useState<string | null>(null)
  const [hot, setHot] = useState<string | null>(null)

  useEffect(() => {
    const node = root.current
    if (!node || !("IntersectionObserver" in window)) return
    const observer = new IntersectionObserver(([entry]) => {
      node.toggleAttribute("data-paused", !entry?.isIntersecting)
    })
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  function move(event: PointerEvent<HTMLDivElement>) {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return
    if (event.pointerType === "touch") return
    const bounds = event.currentTarget.getBoundingClientRect()
    const x = (event.clientX - bounds.left) / bounds.width - 0.5
    const y = (event.clientY - bounds.top) / bounds.height - 0.5
    event.currentTarget.style.setProperty("--px", x.toFixed(3))
    event.currentTarget.style.setProperty("--py", y.toFixed(3))
    const px = center.x + x * 360
    const py = center.y + y * 360
    let nearest: (typeof nodes)[number] | undefined
    let best = Number.POSITIVE_INFINITY
    for (const node of nodes) {
      const distance = (node.x - px) ** 2 + (node.y - py) ** 2
      if (distance < best) {
        best = distance
        nearest = node
      }
    }
    setHot(nearest?.id ?? null)
  }

  function choose(id: string) {
    setActive(id)
  }

  function onKey(event: KeyboardEvent<SVGGElement>, id: string) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault()
      choose(id)
    }
  }

  return (
    <figure className="setu-pulse m-0" ref={root}>
      <div
        className="relative mx-auto aspect-square w-full max-w-[28rem]"
        onPointerMove={move}
        onPointerLeave={(event) => {
          event.currentTarget.style.setProperty("--px", "0")
          event.currentTarget.style.setProperty("--py", "0")
          setHot(null)
        }}
      >
        <svg className="setu-stage h-full w-full" viewBox="0 0 420 430" role="img" aria-label="SetuPulse. Citizens, workforce, fleet, and facilities connected around one bridge.">
          <g fill="none" stroke="currentColor" strokeOpacity="0.16">
            <circle cx="210" cy="210" r="92" />
            <circle cx="210" cy="210" r="136" />
          </g>
          {nodes.map((node) => {
            const path = linkPath(node.x, node.y)
            return (
              <path key={`${node.id}-track`} d={path} fill="none" stroke="currentColor" strokeOpacity="0.28" strokeWidth="1.25" />
            )
          })}
          {nodes.map((node) => (
            <path key={`${node.id}-flow`} className="setu-flow" d={linkPath(node.x, node.y)} fill="none" stroke="#B18A50" strokeWidth="1.4" strokeLinecap="round" />
          ))}
          {nodes.map((node, index) => (
            <circle
              key={`${node.id}-signal`}
              className="setu-signal"
              r="3.1"
              fill="#B18A50"
              style={{ offsetPath: `path('${linkPath(node.x, node.y)}')`, animationDelay: `${index * 0.55}s` }}
            />
          ))}
          <g className="setu-orb">
            <circle cx="210" cy="210" r="62" fill="#F4EFE4" />
            <circle cx="210" cy="210" r="54" fill="#F8F5EF" stroke="#B18A50" strokeWidth="1.2" />
            <path d="M178 222h64" stroke="#B18A50" strokeWidth="2.2" strokeLinecap="round" />
            <path d="M186 222v-12M234 222v-12" stroke="#14353F" strokeWidth="2.4" strokeLinecap="round" />
            <path d="M186 210c8-12 40-12 48 0" fill="none" stroke="#14353F" strokeWidth="2.6" strokeLinecap="round" />
          </g>
          {nodes.map((node) => (
            <g
              key={node.id}
              className="setu-node"
              data-hot={hot === node.id}
              data-active={active === node.id}
              tabIndex={0}
              role="button"
              aria-pressed={active === node.id}
              aria-label={node.label}
              onClick={() => choose(node.id)}
              onKeyDown={(event) => onKey(event, node.id)}
              style={{ cursor: "pointer" }}
            >
              <circle className="setu-ripple" cx={node.x} cy={node.y} r="22" fill="none" stroke="#B18A50" style={{ transformOrigin: `${node.x}px ${node.y}px` }} />
              <circle className="setu-disc" cx={node.x} cy={node.y} r="22" fill="#FFFFFF" stroke="#14353F" strokeWidth="1.2" />
              <NodeIcon name={node.icon} x={node.x} y={node.y} />
              <text
                x={labelX(node.id, node.x)}
                y={labelY(node.id, node.y)}
                textAnchor="middle"
                fill="currentColor"
                fontSize="14"
                fontWeight="600"
                fontFamily="Manrope, sans-serif"
              >
                {node.label}
              </text>
            </g>
          ))}
        </svg>
      </div>
      <figcaption className="mt-1 text-center">
        <p className="flex items-center justify-center gap-3 text-lg font-semibold tracking-tight text-forest">
          <span className="h-px w-8 bg-amber" aria-hidden="true" />
          SetuPulse
          <span className="h-px w-8 bg-amber" aria-hidden="true" />
        </p>
        <p className="mt-1 text-sm text-teal">Connected resources. Coordinated communities.</p>
        <p className="mt-1 text-xs text-teal">An illustration of coordination. Not a live city feed.</p>
      </figcaption>
    </figure>
  )
}

function linkPath(x: number, y: number) {
  const midX = center.x + (x - center.x) * 0.55
  const midY = center.y + (y - center.y) * 0.55
  const elbowX = Math.abs(x - center.x) > Math.abs(y - center.y) ? midX : center.x
  const elbowY = Math.abs(x - center.x) > Math.abs(y - center.y) ? center.y : midY
  return `M${center.x} ${center.y} L${elbowX} ${elbowY} L${x} ${y}`
}

function labelX(_id: string, x: number) {
  return x
}

function labelY(id: string, y: number) {
  if (id === "citizens") return y - 34
  return y + 40
}

function NodeIcon({ name, x, y }: { name: string; x: number; y: number }) {
  const transform = `translate(${x - 9} ${y - 9})`
  if (name === "people") {
    return (
      <g transform={transform} fill="none" stroke="#14353F" strokeWidth="1.4" strokeLinecap="round">
        <circle cx="6" cy="5" r="2" />
        <circle cx="12" cy="6" r="1.7" />
        <path d="M2.5 14c.4-2.2 1.8-3.2 3.5-3.2s3.1 1 3.5 3.2" />
        <path d="M10 14c.3-1.6 1.2-2.4 2.4-2.4 1.1 0 2 .7 2.3 2.2" />
      </g>
    )
  }
  if (name === "crew") {
    return (
      <g transform={transform} fill="none" stroke="#14353F" strokeWidth="1.4" strokeLinecap="round">
        <path d="M4 9c.3-3 2-5 5-5s4.7 2 5 5" />
        <path d="M3 9h12" />
        <path d="M7 14.5v-3h4v3" />
      </g>
    )
  }
  if (name === "truck") {
    return (
      <g transform={transform} fill="none" stroke="#14353F" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M2 12V7h7v5" />
        <path d="M9 9h3l2 3h2v2H2" />
        <circle cx="5.5" cy="13.5" r="1.1" />
        <circle cx="13" cy="13.5" r="1.1" />
      </g>
    )
  }
  return (
    <g transform={transform} fill="none" stroke="#14353F" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 15V7l6-3 6 3v8" />
      <path d="M7.5 15v-4h3v4" />
    </g>
  )
}
