import { useState, useEffect, useRef, useMemo } from 'react'
import { Film, Captions, AudioLines } from 'lucide-react'
import { cx } from '../cx'
import { fmtTime } from '../tags'

const LABEL_W = 150
const ROW_H = 52
const TRACKS = [
  { key: 'video', label: 'Vídeo', icon: Film, tone: 'bg-raised-2 text-ink', edge: 'var(--c-video-edge)' },
  { key: 'caption', label: 'Legenda', icon: Captions, tone: 'bg-accent text-accent-ink', edge: 'color-mix(in srgb, var(--c-accent) 62%, #3a0d00)' },
  { key: 'audio', label: 'Áudio', icon: AudioLines, tone: 'bg-[var(--c-audio)] text-[#04261c]', edge: 'var(--c-audio-edge)' },
]

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export default function Timeline({ videoRef, videoSrc, duration, segmentos, inicioGlobal = 0, theme, currentTime = 0, onSeek }) {
  const canvasRef = useRef(null)
  const areaRef = useRef(null)
  const playheadRef = useRef(null)
  const rafRef = useRef(null)
  const [waveform, setWaveform] = useState(null)
  const [loading, setLoading] = useState(true)
  const [thumbs, setThumbs] = useState([])
  const [activeIdx, setActiveIdx] = useState(-1)
  const [canvasW, setCanvasW] = useState(0)

  const blocks = useMemo(() => {
    if (!duration) return []
    return (segmentos || [])
      .map((s, i) => {
        const start = Math.max(0, s.inicio - inicioGlobal)
        const end = Math.min(duration, s.fim - inicioGlobal)
        return { i, start, end, text: (s.texto || s.text || '').trim() }
      })
      .filter(b => b.end > b.start && b.start < duration)
  }, [segmentos, inicioGlobal, duration])

  // Audio waveform + filmstrip, decoded from the clean clip
  useEffect(() => {
    if (!videoSrc) return
    let cancelled = false
    async function init() {
      setLoading(true)
      try {
        const audioCtx = new (window.AudioContext || window.webkitAudioContext)()
        const res = await fetch(videoSrc)
        const buf = await audioCtx.decodeAudioData(await res.arrayBuffer())
        audioCtx.close()
        if (cancelled) return
        const ch = buf.getChannelData(0)
        const samples = 240
        const block = Math.floor(ch.length / samples)
        const peaks = []
        for (let i = 0; i < samples; i++) {
          let max = 0
          for (let j = 0; j < block; j++) { const v = Math.abs(ch[i * block + j] || 0); if (v > max) max = v }
          peaks.push(max)
        }
        const top = Math.max(...peaks, 0.001)
        setWaveform(peaks.map(p => p / top))
        setLoading(false)

        const video = document.createElement('video')
        video.src = videoSrc
        video.crossOrigin = 'anonymous'
        video.muted = true
        video.load()
        await new Promise(r => { video.onloadedmetadata = r })
        const count = 14
        const out = []
        for (let i = 0; i < count; i++) {
          if (cancelled) return
          const t = Math.min((i / count) * buf.duration + 0.05, buf.duration - 0.1)
          await new Promise(r => {
            const done = () => { video.removeEventListener('seeked', done); r() }
            video.addEventListener('seeked', done)
            video.currentTime = t
          })
          const c = document.createElement('canvas')
          c.width = 54; c.height = 96
          c.getContext('2d').drawImage(video, 0, 0, 54, 96)
          out.push(c.toDataURL('image/jpeg', 0.6))
        }
        if (!cancelled) setThumbs(out)
      } catch {
        if (!cancelled) { setWaveform(null); setLoading(false) }
      }
    }
    init()
    return () => { cancelled = true }
  }, [videoSrc])

  // Track canvas width changes
  useEffect(() => {
    const el = canvasRef.current
    if (!el) return
    const ro = new ResizeObserver(() => setCanvasW(el.offsetWidth))
    ro.observe(el)
    return () => ro.disconnect()
  }, [loading])

  // Draw waveform (re-draw on theme or size change)
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !waveform || !canvasW) return
    const dpr = window.devicePixelRatio || 1
    const w = canvas.offsetWidth
    const h = canvas.offsetHeight
    canvas.width = w * dpr
    canvas.height = h * dpr
    const ctx = canvas.getContext('2d')
    ctx.scale(dpr, dpr)
    ctx.clearRect(0, 0, w, h)
    ctx.fillStyle = cssVar('--c-audio-wave') || 'rgb(0 0 0 / 0.4)'
    const bw = w / waveform.length
    const mid = h / 2
    for (let i = 0; i < waveform.length; i++) {
      const bh = Math.max(1.5, waveform[i] * h * 0.72)
      const x = i * bw + bw * 0.2
      const r = Math.min(1.5, (bw * 0.6) / 2)
      ctx.beginPath()
      ctx.roundRect(x, mid - bh / 2, bw * 0.6, bh, r)
      ctx.fill()
    }
  }, [waveform, theme, canvasW])

  // Playhead + active caption follow the video
  useEffect(() => {
    let last = -2
    function tick() {
      const v = videoRef.current
      if (v && duration > 0) {
        const pct = Math.min(100, (v.currentTime / duration) * 100)
        if (playheadRef.current) playheadRef.current.style.left = `${pct}%`
        const t = v.currentTime
        const idx = blocks.findIndex(b => t >= b.start && t <= b.end)
        if (idx !== last) { last = idx; setActiveIdx(idx) }
      }
      rafRef.current = requestAnimationFrame(tick)
    }
    rafRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafRef.current)
  }, [videoRef, duration, blocks])

  function seekTo(t) {
    const clamped = Math.max(0, Math.min(duration || 0, t))
    if (videoRef.current) videoRef.current.currentTime = clamped
    onSeek?.(clamped)
  }
  function seekFromEvent(e) {
    const rect = areaRef.current.getBoundingClientRect()
    seekTo(((e.clientX - rect.left) / rect.width) * (duration || 0))
  }
  function handleMouseDown(e) {
    if (e.button !== 0) return
    seekFromEvent(e)
    const onMove = (ev) => seekFromEvent(ev)
    const onUp = () => { window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp) }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
  }
  function handleKey(e) {
    const v = videoRef.current
    if (!v) return
    if (e.key === 'ArrowRight') { e.preventDefault(); seekTo(v.currentTime + (e.shiftKey ? 5 : 1)) }
    if (e.key === 'ArrowLeft') { e.preventDefault(); seekTo(v.currentTime - (e.shiftKey ? 5 : 1)) }
  }

  const ticks = useMemo(() => {
    if (!duration) return []
    const major = duration <= 30 ? 5 : duration <= 90 ? 10 : 30
    const minor = major / 5
    const out = []
    for (let t = 0; t <= duration + 0.001; t += minor) {
      const isMajor = Math.abs(t / major - Math.round(t / major)) < 0.001
      out.push({ t, isMajor })
    }
    return out
  }, [duration])

  const pct = (t) => `${(t / (duration || 1)) * 100}%`

  return (
    <div className="relative select-none pb-2">
      <div className="grid" style={{ gridTemplateColumns: `${LABEL_W}px minmax(0,1fr)`, gridTemplateRows: `30px repeat(3, ${ROW_H}px)` }}>
        {/* Ruler */}
        <div className="flex items-end pl-4 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-3">Faixas</div>
        <div className="relative mr-5">
          {ticks.map(({ t, isMajor }) => (
            <div key={t} className="absolute bottom-0" style={{ left: pct(t) }}>
              <div className={cx('w-px', isMajor ? 'h-2 bg-ink-3' : 'h-1 bg-ink-4')} />
              {isMajor && t > 0 && <span className={cx('absolute bottom-3 text-[11px] text-ink-3 tnum whitespace-nowrap', t >= duration - 0.5 ? '-translate-x-full' : '-translate-x-1/2')}>{fmtTime(t)}</span>}
            </div>
          ))}
        </div>

        {/* Track headers */}
        {TRACKS.map((tr, ri) => (
          <div key={tr.key} className="flex items-center gap-2.5 pl-4 shadow-[inset_0_0.5px_0_var(--c-line)]" style={{ gridRow: ri + 2, gridColumn: 1 }}>
            <span className={cx('w-7 h-7 rounded-[8px] flex items-center justify-center shrink-0', tr.tone)} style={{ boxShadow: `0 2px 0 ${tr.edge}` }}>
              <tr.icon size={15} strokeWidth={2.2} />
            </span>
            <span className="text-[13px] font-semibold text-ink-2 truncate">{tr.label}</span>
          </div>
        ))}

        <div
          ref={areaRef}
          role="slider"
          tabIndex={0}
          aria-label="Linha do tempo"
          aria-valuemin={0}
          aria-valuemax={Math.round(duration || 0)}
          aria-valuenow={Math.round(currentTime)}
          aria-valuetext={`${fmtTime(currentTime)} de ${fmtTime(duration || 0)}`}
          onMouseDown={handleMouseDown}
          onKeyDown={handleKey}
          className="relative cursor-text outline-none mr-5 focus-visible:shadow-[0_0_0_2px_var(--c-accent)] rounded-[10px]"
          style={{ gridRow: '2 / span 3', gridColumn: 2, display: 'grid', gridTemplateRows: `repeat(3, ${ROW_H}px)` }}
        >
          {/* Video: filmstrip clip */}
          <div className="flex items-center">
            <div className="clip3d clip-video flex w-full h-9 rounded-[10px] overflow-hidden">
              {(thumbs.length ? thumbs : Array.from({ length: 14 })).map((src, i) => (
                <div key={i} className="flex-1 h-full overflow-hidden shadow-[inset_-0.5px_0_0_rgb(0_0_0/0.35)]">
                  {src ? <img src={src} alt="" className="w-full h-full object-cover pointer-events-none" draggable={false} /> : <div className="w-full h-full skeleton" />}
                </div>
              ))}
            </div>
          </div>

          {/* Captions: one clip per segment */}
          <div className="relative flex items-center">
            <div className="relative w-full h-9">
              {blocks.length === 0 && (
                <span className="absolute inset-0 flex items-center px-1 text-[12px] text-ink-3">{duration ? 'Sem legendas neste corte' : ''}</span>
              )}
              {blocks.map((b, k) => (
                <button
                  key={b.i}
                  type="button"
                  title={b.text}
                  tabIndex={-1}
                  data-active={k === activeIdx ? '' : undefined}
                  onMouseDown={(e) => { e.stopPropagation(); seekTo(b.start + 0.01) }}
                  className="clip3d clip-caption absolute inset-y-0 rounded-[9px] px-2 text-left text-[12px] font-semibold leading-[36px] overflow-hidden whitespace-nowrap text-ellipsis"
                  style={{ left: `calc(${pct(b.start)} + 1.5px)`, width: `calc(${pct(b.end - b.start)} - 3px)`, zIndex: k === activeIdx ? 2 : 1 }}
                >
                  {b.text}
                </button>
              ))}
            </div>
          </div>

          {/* Audio: waveform clip */}
          <div className="flex items-center">
            {loading
              ? <div className="w-full h-9 rounded-[10px] skeleton" />
              : waveform
                ? <div className="clip3d clip-audio w-full h-9 rounded-[10px] overflow-hidden"><canvas ref={canvasRef} className="w-full h-full block" /></div>
                : <span className="px-1 text-[12px] text-ink-3">Não deu para ler o áudio</span>}
          </div>

          {/* Playhead spans ruler + all tracks */}
          <div ref={playheadRef} className="absolute -top-[30px] bottom-0 w-0 pointer-events-none z-[5]" style={{ left: '0%' }}>
            <div className="absolute top-[8px] -translate-x-1/2 w-3.5 h-3.5 rounded-full bg-accent shadow-[0_0_0_2.5px_var(--c-surface),0_2px_4px_rgb(0_0_0/0.35)]" />
            <div className="absolute top-[18px] bottom-0 -translate-x-1/2 w-[2px] bg-accent rounded-full" />
          </div>
        </div>

        {/* Row separators across the track area */}
        {[0, 1, 2].map(r => (
          <div key={r} className="pointer-events-none shadow-[inset_0_0.5px_0_var(--c-line)]" style={{ gridRow: r + 2, gridColumn: 2 }} />
        ))}
      </div>
    </div>
  )
}
