/**
 * SwachhaSetu LiveOrb.
 * Interaction principles (pointer gaze, idle glance, blink envelope, on-screen
 * pause, reduced-motion hold) follow the supplied LiveOrb reference text.
 * That reference did not include a license, so this is an original SVG
 * implementation. It is a brand mark, not a chatbot.
 */
import { useEffect, useId, useRef, useState } from "react"
import type { PointerEvent as ReactPointerEvent } from "react"
import "./live-orb.css"

const IVORY = "#F3F0E9"
const CHAMPAGNE = "#CDBA96"
const FOREST = "#102A23"
const EYE = "#101110"
const IDLE_MS = 3000
const REST = { x: 0, y: 0.08 }

type Gaze = { x: number; y: number }

export function LiveOrb({
  size = 28,
  interactive = false,
  blink = true,
  className = "",
}: {
  size?: number
  interactive?: boolean
  blink?: boolean
  className?: string
}) {
  const uid = useId().replace(/:/g, "")
  const rootRef = useRef<HTMLSpanElement | null>(null)
  const lookRef = useRef<Gaze>({ ...REST })
  const targetRef = useRef<Gaze>({ ...REST })
  const glanceRef = useRef<Gaze>({ ...REST })
  const [look, setLook] = useState<Gaze>({ ...REST })
  const [lid, setLid] = useState(0)
  const [press, setPress] = useState(false)

  useEffect(() => {
    const root = rootRef.current
    if (!root) return
    const reduceMq = window.matchMedia?.("(prefers-reduced-motion: reduce)")
    const reducedNow = () => Boolean(reduceMq?.matches)
    let destroyed = false
    let raf = 0
    let onScreen = true
    let last = performance.now()
    let clock = 0
    let nextBlink = 1600 + Math.random() * 2200
    let blinkAt = -10_000
    let nextGlance = 700 + Math.random() * 900
    let pointerAt = -Infinity

    const moving = () => onScreen && !reducedNow() && document.visibilityState !== "hidden"

    const wake = () => {
      if (raf || destroyed) return
      last = performance.now()
      raf = requestAnimationFrame(tick)
    }

    const onMove = (event: PointerEvent) => {
      if (!interactive) return
      const rect = root.getBoundingClientRect()
      if (rect.width <= 0 || rect.height <= 0) return
      const dx = (event.clientX - (rect.left + rect.width / 2)) / (rect.width / 2)
      const dy = (rect.top + rect.height / 2 - event.clientY) / (rect.height / 2)
      targetRef.current = {
        x: Math.min(1, Math.max(-1, dx)),
        y: Math.min(1, Math.max(-1, dy)),
      }
      pointerAt = performance.now()
      if (onScreen) wake()
    }

    const tick = (now: number) => {
      raf = 0
      const dt = Math.min(50, Math.max(0, now - last))
      last = now
      const live = moving()
      if (live) clock += dt
      const reduce = reducedNow()
      const steering = interactive && now - pointerAt < IDLE_MS
      if (!steering && live && clock >= nextGlance) {
        const back = Math.random() < 0.3
        glanceRef.current = back
          ? { ...REST }
          : { x: (Math.random() * 2 - 1) * 0.8, y: (Math.random() * 2 - 1) * 0.5 }
        nextGlance = clock + 900 + Math.random() * 2100
      }
      const goal = steering ? targetRef.current : reduce || !interactive ? REST : glanceRef.current
      const ease = live ? (steering ? 0.16 : 0.1) : 1
      lookRef.current = {
        x: lookRef.current.x + (goal.x - lookRef.current.x) * ease,
        y: lookRef.current.y + (goal.y - lookRef.current.y) * ease,
      }
      if (!reduce && blink && live && clock >= nextBlink) {
        blinkAt = clock
        nextBlink = clock + 2200 + Math.random() * 3800
      }
      const bt = (clock - blinkAt) / 1000
      let b = 0
      if (!reduce && blink) {
        if (bt < 0.055) b = bt / 0.055
        else if (bt < 0.1) b = 1
        else if (bt < 0.18) b = 1 - (bt - 0.1) / 0.08
      }
      setLook({ ...lookRef.current })
      setLid(b)
      if (live && !destroyed) raf = requestAnimationFrame(tick)
    }

    if (interactive) window.addEventListener("pointermove", onMove, { passive: true })
    const io = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver((entries) => {
      onScreen = entries.some((entry) => entry.isIntersecting)
      wake()
    })
    io?.observe(root)
    const onVis = () => wake()
    document.addEventListener("visibilitychange", onVis)
    reduceMq?.addEventListener("change", onVis)
    if (interactive || blink) wake()
    else {
      lookRef.current = { ...REST }
      setLook({ ...REST })
    }

    return () => {
      destroyed = true
      cancelAnimationFrame(raf)
      io?.disconnect()
      document.removeEventListener("visibilitychange", onVis)
      reduceMq?.removeEventListener("change", onVis)
      window.removeEventListener("pointermove", onMove)
    }
  }, [interactive, blink])

  const onDown = (event: ReactPointerEvent<HTMLSpanElement>) => {
    if (event.pointerType === "mouse" && event.button !== 0) return
    setPress(true)
    lookRef.current = { x: 0, y: -0.12 }
    setLook({ x: 0, y: -0.12 })
    setLid(1)
  }
  const onUp = () => {
    setPress(false)
    setLid(0)
  }

  const ex = look.x * 5.2
  const ey = -look.y * 4.4
  const eyeScale = 1 - lid * 0.92

  return (
    <span
      ref={rootRef}
      className={"ss-orb" + (press ? " is-press" : "") + (className ? " " + className : "")}
      style={{ width: size, height: size }}
      data-testid="live-orb"
      onPointerDown={interactive ? onDown : undefined}
      onPointerUp={interactive ? onUp : undefined}
      onPointerLeave={interactive ? onUp : undefined}
      onPointerCancel={interactive ? onUp : undefined}
    >
      <svg viewBox="0 0 80 96" width={size} height={size} aria-hidden="true">
        <defs>
          <radialGradient id={uid + "-body"} cx="34%" cy="22%" r="82%">
            <stop offset="0" stopColor={IVORY} />
            <stop offset=".38" stopColor={CHAMPAGNE} />
            <stop offset=".72" stopColor="#1a4a42" />
            <stop offset="1" stopColor={FOREST} />
          </radialGradient>
          <radialGradient id={uid + "-shine"} cx="32%" cy="26%" r="42%">
            <stop offset="0" stopColor="#fff" stopOpacity=".55" />
            <stop offset="1" stopColor="#fff" stopOpacity="0" />
          </radialGradient>
        </defs>
        <ellipse cx="40" cy="90" rx="18" ry="3.4" fill="#101110" opacity=".18" />
        <g fill={FOREST}>
          <path d="M40 16C28 6 14 12 20 24c8-4 14-4 20-2Z" />
          <path d="M40 16C52 5 70 12 60 25c-8-5-14-5-20-3Z" />
          <path d="M39.2 16h1.6v10h-1.6z" />
        </g>
        <circle cx="40" cy="54" r="26" fill={"url(#" + uid + "-body)"} />
        <circle cx="40" cy="54" r="26" fill={"url(#" + uid + "-shine)"} />
        <g transform={`translate(${ex} ${ey})`}>
          <Eye cx={31.2} cy={53} scaleY={eyeScale} />
          <Eye cx={48.8} cy={53} scaleY={eyeScale} />
        </g>
      </svg>
    </span>
  )
}

function Eye({ cx, cy, scaleY }: { cx: number; cy: number; scaleY: number }) {
  return (
    <g transform={`translate(${cx} ${cy}) scale(1 ${scaleY})`}>
      <ellipse cx="0" cy="0" rx="6.1" ry="7.8" fill={EYE} />
      <circle cx="-1.8" cy="-2.5" r="1.9" fill="#fff" />
    </g>
  )
}

export function BrandLogo({
  size = 28,
  interactive = false,
  wordmark = false,
  className = "",
}: {
  size?: number
  interactive?: boolean
  wordmark?: boolean
  className?: string
}) {
  return (
    <span className={"ss-brand" + (className ? " " + className : "")}>
      <LiveOrb size={size} interactive={interactive} blink={interactive} />
      {wordmark ? <span className="ss-wordmark">SwachhaSetu</span> : null}
    </span>
  )
}
