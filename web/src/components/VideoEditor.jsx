import { useState, useEffect, useRef, useCallback } from 'react'
import { cx } from '../cx'
import {
  ChevronLeft, ChevronDown, RotateCcw, ZoomIn, ZoomOut, Undo2, Redo2,
  Play, Pause, StepBack, StepForward, Move, MousePointer2, Check,
  Palette, Type, Crop,
} from 'lucide-react'
import LiveSubtitle from './LiveSubtitle'
import Timeline from './Timeline'
import { StyleTiles, Section } from './ConfigPanel'
import { Button, IconButton, Field, Slider, Toggle, ColorSwatch, Rail } from '../ui'
import { fmtTime } from '../tags'

const FONT_OPTIONS = [
  { value: 'fira-sans', label: 'Fira Sans', css: "'Fira Sans', sans-serif", weight: 600 },
  { value: 'fira-condensed', label: 'Fira Condensed', css: "'Fira Sans Condensed', sans-serif", weight: 700 },
  { value: 'open-sans', label: 'Open Sans', css: "'Open Sans', sans-serif", weight: 700 },
  { value: 'montserrat', label: 'Montserrat', css: "'Montserrat', sans-serif", weight: 800 },
  { value: 'poppins', label: 'Poppins', css: "'Poppins', sans-serif", weight: 700 },
  { value: 'rubik', label: 'Rubik', css: "'Rubik', sans-serif", weight: 700 },
  { value: 'raleway', label: 'Raleway', css: "'Raleway', sans-serif", weight: 700 },
  { value: 'oswald', label: 'Oswald', css: "'Oswald', sans-serif", weight: 700 },
  { value: 'teko', label: 'Teko', css: "'Teko', sans-serif", weight: 700 },
  { value: 'anton', label: 'Anton', css: "'Anton', sans-serif", weight: 400 },
  { value: 'bebas-neue', label: 'Bebas Neue', css: "'Bebas Neue', sans-serif", weight: 400 },
  { value: 'league-spartan', label: 'League Spartan', css: "'League Spartan', sans-serif", weight: 700 },
  { value: 'roboto-slab', label: 'Roboto Slab', css: "'Roboto Slab', serif", weight: 700 },
]

function initialFrom(config) {
  return {
    font_size: config?.font_size || 52,
    text_margin_bottom: config?.text_margin_bottom || 180,
    subtitle_style: config?.subtitle_style || 'karaoke',
    font_family: config?.font_family || 'fira-sans',
    highlight_color: config?.highlight_color || '#FFFF32',
    base_color: config?.base_color || '#B4B4B4',
    crop_vertical: config?.crop_vertical ?? true,
  }
}

const TABS = [
  { value: 'look', label: 'Visual', icon: Palette },
  { value: 'font', label: 'Fonte', icon: Type },
  { value: 'frame', label: 'Vídeo', icon: Crop },
]

const fmtTenths = (t) => {
  const s = Math.max(0, t || 0)
  return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}.${Math.floor((s * 10) % 10)}`
}

function useFolds(storageKey) {
  const [closed, setClosed] = useState(() => {
    try { return JSON.parse(localStorage.getItem(storageKey)) || {} } catch { return {} }
  })
  return (id) => ({
    open: !closed[id],
    onToggle: () => setClosed(prev => {
      const next = { ...prev, [id]: !prev[id] }
      localStorage.setItem(storageKey, JSON.stringify(next))
      return next
    }),
  })
}

function ToolKey({ label, active, onClick, children }) {
  return (
    <Button variant={active ? 'key-accent' : 'key'} size="field" className="!px-0 w-10" aria-label={label} title={label} aria-pressed={active} onClick={onClick}>
      {children}
    </Button>
  )
}

function FontList({ value, onChange }) {
  const listRef = useRef(null)
  useEffect(() => {
    listRef.current?.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: 'nearest' })
  }, [value])
  return (
    <div ref={listRef} role="listbox" aria-label="Fonte da legenda" className="field max-h-[220px] overflow-y-auto rounded-[14px] p-1">
      {FONT_OPTIONS.map(f => {
        const on = f.value === value
        return (
          <button
            key={f.value}
            type="button"
            role="option"
            aria-selected={on}
            onClick={() => onChange(f.value)}
            className={cx('w-full flex items-center justify-between h-10 px-3 rounded-[10px] text-left transition-colors', on ? 'bg-accent text-accent-ink' : 'text-ink hover:bg-raised')}
          >
            <span className="text-[16px] leading-none truncate" style={{ fontFamily: f.css, fontWeight: f.weight }}>{f.label}</span>
            {on && <Check size={15} className="shrink-0" />}
          </button>
        )
      })}
    </div>
  )
}

export default function VideoEditor({ cut, config, theme, onRerender, onClose, processing }) {
  const [editConfig, setEditConfig] = useState(() => initialFrom(config))
  const [history, setHistory] = useState(() => [initialFrom(config)])
  const [historyIdx, setHistoryIdx] = useState(0)
  const [playbackSpeed, setPlaybackSpeed] = useState(1)
  const [isPlaying, setIsPlaying] = useState(false)
  const [zoom, setZoom] = useState(100)
  const [dragMode, setDragMode] = useState(false)
  const [meta, setMeta] = useState(null)
  const [tab, setTab] = useState(() => {
    const t = localStorage.getItem('ft-editor-tab')
    return TABS.some(x => x.value === t) ? t : 'look'
  })
  const [timelineOpen, setTimelineOpen] = useState(() => localStorage.getItem('ft-timeline') !== '0')
  const fold = useFolds('ft-editor-folds')
  const [videoDuration, setVideoDuration] = useState(0)
  const [currentTime, setCurrentTime] = useState(0)
  const previewVideoRef = useRef(null)
  const timeRafRef = useRef(null)

  useEffect(() => {
    if (!cut?.cut_id) return
    fetch(`/api/cut/${encodeURIComponent(cut.cut_id)}`)
      .then(r => (r.ok ? r.json() : null))
      .then(d => setMeta(d))
      .catch(() => {})
  }, [cut?.cut_id])

  useEffect(() => {
    let lastSec = -1
    function tick() {
      const v = previewVideoRef.current
      if (v) {
        const sec = Math.floor(v.currentTime * 10)
        if (sec !== lastSec) { lastSec = sec; setCurrentTime(v.currentTime) }
      }
      timeRafRef.current = requestAnimationFrame(tick)
    }
    timeRafRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(timeRafRef.current)
  }, [])

  function handleChange(key, value) {
    const next = { ...editConfig, [key]: value }
    setEditConfig(next)
    setHistory(prev => {
      const trimmed = prev.slice(0, historyIdx + 1)
      trimmed.push(next)
      if (trimmed.length > 50) trimmed.shift()
      return trimmed
    })
    setHistoryIdx(i => Math.min(i + 1, 49))
  }

  function handleUndo() {
    if (historyIdx <= 0) return
    setHistoryIdx(historyIdx - 1)
    setEditConfig(history[historyIdx - 1])
  }
  function handleRedo() {
    if (historyIdx >= history.length - 1) return
    setHistoryIdx(historyIdx + 1)
    setEditConfig(history[historyIdx + 1])
  }

  const togglePlayPause = useCallback(() => {
    const v = previewVideoRef.current
    if (!v) return
    if (v.paused) v.play()
    else v.pause()
  }, [])

  function stepFrame(direction) {
    const v = previewVideoRef.current
    if (!v) return
    v.pause()
    v.currentTime = Math.max(0, v.currentTime + direction * (1 / 30))
  }

  function cycleSpeed() {
    const speeds = [0.5, 1, 1.5, 2]
    const next = speeds[(speeds.indexOf(playbackSpeed) + 1) % speeds.length]
    setPlaybackSpeed(next)
    if (previewVideoRef.current) previewVideoRef.current.playbackRate = next
  }

  // Space = play/pause; Ctrl+Z / Ctrl+Shift+Z = undo/redo
  useEffect(() => {
    function onKey(e) {
      const tag = e.target.tagName
      if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return
      if (e.key === ' ' && !e.target.closest('button')) { e.preventDefault(); togglePlayPause() }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault()
        if (e.shiftKey) handleRedo(); else handleUndo()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const videoSrc = `/api/cut/${encodeURIComponent(cut.cut_id || cut.arquivo)}/clean`
  const metaDuration = meta && meta.fim > meta.inicio ? meta.fim - meta.inicio : 0
  const duration = videoDuration || metaDuration
  const dirty = historyIdx > 0

  function chooseTab(t) { setTab(t); localStorage.setItem('ft-editor-tab', t) }
  function toggleTimeline() {
    setTimelineOpen(v => { localStorage.setItem('ft-timeline', v ? '0' : '1'); return !v })
  }

  return (
    <div className="h-full pt-[52px] flex flex-col bg-window">
      {/* Editor header */}
      <div className="h-[60px] shrink-0 flex items-center gap-3 px-3">
        <Button variant="key" size="xs" className="rounded-[10px] !pl-2" onClick={onClose}><ChevronLeft size={16} /> Cortes</Button>
        <div className="min-w-0 flex items-center gap-2.5 flex-1">
          <h1 className="text-[15px] font-semibold tracking-[-0.01em] truncate" title={cut.titulo}>{cut.titulo}</h1>
          <span className="field shrink-0 text-[11.5px] font-semibold text-ink-2 rounded-full px-2 leading-[22px]">9:16</span>
          {duration > 0 && <span className="field shrink-0 text-[11.5px] font-semibold tnum text-ink-2 rounded-full px-2 leading-[22px]">{fmtTime(duration)}</span>}
          {dirty && <span className="shrink-0 flex items-center gap-1.5 text-[12.5px] text-ink-3"><span className="w-1.5 h-1.5 rounded-full bg-accent" />Alterações não renderizadas</span>}
        </div>
        <Button variant="key-accent" size="field" onClick={() => onRerender(editConfig)} loading={processing}>
          {!processing && <RotateCcw size={15} />} {processing ? 'Renderizando' : 'Re-renderizar'}
        </Button>
      </div>

      <div className="flex-1 min-h-0 flex flex-col gap-3 px-3 pb-3">
        <div className="flex-1 min-h-0 flex gap-3">
          {/* Inspector */}
          <aside aria-label="Propriedades da legenda" className="w-[316px] shrink-0 min-h-0 flex flex-col gap-3">
            <Rail options={TABS} value={tab} onChange={chooseTab} label="Propriedades" idPrefix="ed" />
            <div
              key={tab}
              role="tabpanel"
              id={`ed-panel-${tab}`}
              aria-labelledby={`ed-tab-${tab}`}
              className="flex-1 min-h-0 overflow-y-auto bg-surface rounded-[18px] shadow-[0_0_0_0.5px_var(--c-line)] anim-rise"
            >
              {tab === 'look' && (
                <>
                  <Section first title="Estilo" {...fold('style')}>
                    <StyleTiles value={editConfig.subtitle_style} onChange={(v) => handleChange('subtitle_style', v)} highlight={editConfig.highlight_color} base={editConfig.base_color} fontFamily={editConfig.font_family} poster={`/api/cuts/${encodeURIComponent(cut.arquivo)}/thumb`} />
                  </Section>
                  <Section title="Cores" {...fold('colors')}>
                    <div className="grid grid-cols-2 gap-2">
                      <ColorSwatch label="Destaque" value={editConfig.highlight_color} onChange={(v) => handleChange('highlight_color', v)} />
                      <ColorSwatch label="Base" value={editConfig.base_color} onChange={(v) => handleChange('base_color', v)} />
                    </div>
                  </Section>
                </>
              )}
              {tab === 'font' && (
                <>
                  <Section first title="Família" {...fold('family')}>
                    <FontList value={editConfig.font_family} onChange={(v) => handleChange('font_family', v)} />
                  </Section>
                  <Section title="Tamanho e posição" {...fold('size')}>
                    <Field label="Tamanho" hint="px">
                      <Slider label="Tamanho da fonte" min={16} max={120} value={editConfig.font_size} onChange={(v) => handleChange('font_size', v)} />
                    </Field>
                    <Field label="Distância da base" hint="px">
                      <Slider label="Distância da base" min={20} max={800} value={editConfig.text_margin_bottom} onChange={(v) => handleChange('text_margin_bottom', v)} />
                    </Field>
                  </Section>
                </>
              )}
              {tab === 'frame' && (
                <Section first title="Enquadramento" {...fold('frame')}>
                  <Field inline label="Recorte vertical 9:16" htmlFor="ed-crop">
                    <Toggle id="ed-crop" checked={editConfig.crop_vertical} onChange={(v) => handleChange('crop_vertical', v)} />
                  </Field>
                  <p className="text-[12.5px] leading-snug text-ink-3">Segue o rosto de quem fala para manter o enquadramento vertical.</p>
                </Section>
              )}
            </div>
          </aside>

          {/* Stage */}
          <section aria-label="Prévia" className="relative flex-1 min-w-0 rounded-[22px] bg-surface overflow-hidden shadow-[0_0_0_0.5px_var(--c-line)]">
            <div className="stage-dots absolute inset-0 pointer-events-none" />
            <div className="absolute inset-0 flex items-center justify-center p-6 pb-16">
              <div className="h-full max-h-full flex items-center justify-center transition-transform duration-200 ease-out" style={{ transform: `scale(${zoom / 100})` }}>
                <div className="relative h-full overflow-hidden rounded-[14px] bg-black pop" style={{ aspectRatio: '9 / 16' }}>
                  <video
                    ref={previewVideoRef}
                    src={videoSrc}
                    className="absolute inset-0 w-full h-full object-cover z-10"
                    playsInline
                    crossOrigin="anonymous"
                    onClick={togglePlayPause}
                    onPlay={() => setIsPlaying(true)}
                    onPause={() => setIsPlaying(false)}
                    onEnded={() => setIsPlaying(false)}
                    onLoadedMetadata={(e) => setVideoDuration(e.target.duration)}
                  />
                  {meta?.segmentos && (
                    <LiveSubtitle
                      videoRef={previewVideoRef}
                      segmentos={meta.segmentos}
                      inicioGlobal={meta.inicio || 0}
                      style={editConfig.subtitle_style}
                      fontFamily={editConfig.font_family}
                      fontSize={editConfig.font_size}
                      marginBottom={editConfig.text_margin_bottom}
                      highlightColor={editConfig.highlight_color}
                      baseColor={editConfig.base_color}
                      onDrag={(y) => handleChange('text_margin_bottom', y)}
                      onResize={(s) => handleChange('font_size', s)}
                      dragMode={dragMode}
                    />
                  )}
                </div>
              </div>
            </div>

            {/* Floating zoom */}
            <div className="absolute left-4 bottom-4 z-20 field rounded-[12px] flex items-center h-10 px-1">
              <IconButton size={32} label="Diminuir zoom" onClick={() => setZoom(z => Math.max(50, z - 25))}><ZoomOut size={16} /></IconButton>
              <button onClick={() => setZoom(100)} title="Zoom 100%" className="w-12 text-center text-[12.5px] font-semibold tnum text-ink-2 hover:text-ink">{zoom}%</button>
              <IconButton size={32} label="Aumentar zoom" onClick={() => setZoom(z => Math.min(200, z + 25))}><ZoomIn size={16} /></IconButton>
            </div>
            {dragMode && (
              <div className="absolute left-1/2 top-4 -translate-x-1/2 z-20 glass pop rounded-full h-9 px-4 flex items-center gap-2 text-[12.5px] text-ink anim-sheet whitespace-nowrap">
                <Move size={14} className="text-accent-text" /> Arraste a legenda no vídeo; puxe o canto para mudar o tamanho
              </div>
            )}
          </section>
        </div>

        {/* Timeline card */}
        <section aria-label="Linha do tempo" className="shrink-0 rounded-[22px] bg-surface shadow-[0_0_0_0.5px_var(--c-line)] overflow-hidden">
          <div className={cx('grid grid-cols-[1fr_auto_1fr] items-center h-[68px] px-4', timelineOpen && 'shadow-[inset_0_-0.5px_0_var(--c-line)]')}>
            <div className="flex items-center gap-2">
              <ToolKey label="Selecionar" active={!dragMode} onClick={() => setDragMode(false)}><MousePointer2 size={17} /></ToolKey>
              <ToolKey label="Mover legenda" active={dragMode} onClick={() => setDragMode(true)}><Move size={17} /></ToolKey>
            </div>
            <div className="flex items-center gap-2">
              <span className="w-16 text-right text-[15px] font-semibold tnum">{fmtTenths(currentTime)}</span>
              <IconButton size={34} label="Quadro anterior" onClick={() => stepFrame(-1)}><StepBack size={18} /></IconButton>
              <button
                onClick={togglePlayPause}
                aria-label={isPlaying ? 'Pausar (Espaço)' : 'Reproduzir (Espaço)'}
                title={isPlaying ? 'Pausar (Espaço)' : 'Reproduzir (Espaço)'}
                className="w-12 h-12 rounded-full bg-ink text-window flex items-center justify-center active:scale-95 transition-transform duration-150 shadow-[0_2px_0_var(--c-key-edge),0_8px_18px_-8px_rgb(0_0_0/0.6)]"
              >
                {isPlaying ? <Pause size={20} fill="currentColor" /> : <Play size={20} fill="currentColor" className="translate-x-0.5" />}
              </button>
              <IconButton size={34} label="Próximo quadro" onClick={() => stepFrame(1)}><StepForward size={18} /></IconButton>
              <span className="w-16 text-[15px] font-semibold tnum text-ink-3">{fmtTenths(duration)}</span>
            </div>
            <div className="flex items-center justify-end gap-1">
              <IconButton size={34} label="Desfazer (Ctrl Z)" onClick={handleUndo} disabled={historyIdx <= 0}><Undo2 size={17} /></IconButton>
              <IconButton size={34} label="Refazer (Ctrl Shift Z)" onClick={handleRedo} disabled={historyIdx >= history.length - 1}><Redo2 size={17} /></IconButton>
              <button onClick={cycleSpeed} title="Velocidade de reprodução" className="field h-8 px-3 ml-1 rounded-full text-[12.5px] font-semibold tnum text-ink-2 hover:text-ink transition-colors">
                {playbackSpeed}×
              </button>
              <span className="w-px h-6 bg-line-2 mx-2" />
              <IconButton size={34} label={timelineOpen ? 'Recolher linha do tempo' : 'Mostrar linha do tempo'} aria-expanded={timelineOpen} onClick={toggleTimeline}>
                <ChevronDown size={18} className={cx('transition-transform duration-300 ease-[var(--ease-spring)]', !timelineOpen && 'rotate-180')} />
              </IconButton>
            </div>
          </div>
          <div className="grid transition-[grid-template-rows] duration-500 ease-[cubic-bezier(0.32,0.72,0,1)]" style={{ gridTemplateRows: timelineOpen ? '1fr' : '0fr' }} inert={!timelineOpen}>
            <div className="min-h-0 overflow-hidden">
              <Timeline
                videoRef={previewVideoRef}
                videoSrc={videoSrc}
                duration={duration}
                segmentos={meta?.segmentos || []}
                inicioGlobal={meta?.inicio || 0}
                theme={theme}
                currentTime={currentTime}
              />
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
