import { useState, useRef, useCallback } from 'react'
import { cx } from '../cx'
import { FONT_CSS } from '../subtitleFonts'
import { ChevronDown, RotateCcw, Bookmark, Plus, Trash2, Check, Captions, Cpu, Wand2 } from 'lucide-react'
import { Field, Slider, Select, Toggle, ColorSwatch, IconButton, Popover, TextInput, Button, Rail } from '../ui'

const STYLE_OPTIONS = [
  { value: 'karaoke', label: 'Karaokê', hint: 'Destaca a palavra falada' },
  { value: 'neon', label: 'Neon', hint: 'Brilho na cor de destaque' },
  { value: 'pop', label: 'Pop', hint: 'Cada palavra salta' },
  { value: 'slide', label: 'Slide', hint: 'Palavras sobem' },
  { value: 'typewriter', label: 'Máquina', hint: 'Letra por letra' },
  { value: 'rainbow', label: 'Arco-íris', hint: 'Uma cor por palavra' },
  { value: 'box', label: 'Caixa', hint: 'Fundo atrás do texto' },
  { value: 'sombra', label: 'Sombra', hint: 'Sombra marcada' },
]

const WORDS = ['olha', 'isso', 'aqui']
const RAINBOW = ['#ff5a5a', '#ffd23f', '#3ddc91']
const OUTLINE = '0 0 0.08em #000, 0 0.05em 0.12em rgb(0 0 0 / 0.8)'

function StylePreview({ style, highlight, base, font }) {
  const common = { fontFamily: font.css, fontWeight: font.weight }
  if (style === 'typewriter') {
    return (
      <span className="pv-line pv-type" style={{ ...common, color: base, textShadow: OUTLINE }}>
        {WORDS.join(' ')}
      </span>
    )
  }
  return (
    <span className="pv-line" style={common}>
      {WORDS.map((w, i) => {
        const hl = i === 1
        const st = { '--hl': highlight, '--base': base, '--i': i, color: base, textShadow: OUTLINE }
        if (style === 'karaoke') Object.assign(st, { color: i === 0 ? highlight : base })
        if (style === 'neon') Object.assign(st, { color: '#fff', textShadow: `0 0 0.12em ${highlight}, 0 0 0.35em ${highlight}, 0 0 0.7em ${highlight}` })
        if (style === 'pop' && hl) Object.assign(st, { color: highlight })
        if (style === 'slide' && hl) Object.assign(st, { color: highlight })
        if (style === 'rainbow') Object.assign(st, { color: RAINBOW[i] })
        if (style === 'box') Object.assign(st, { textShadow: 'none', background: '#000', padding: '0.06em 0.22em', borderRadius: '0.16em', color: hl ? highlight : base })
        if (style === 'sombra') Object.assign(st, { textShadow: '0.09em 0.09em 0 #000, 0.12em 0.12em 0.18em rgb(0 0 0 / 0.6)' })
        return <span key={w} className={cx('pv-word', `pv-${style}`)} style={st}>{w}</span>
      })}
    </span>
  )
}

export function StyleTiles({ value, onChange, disabled, highlight = '#FFFF32', base = '#FFFFFF', fontFamily = 'fira-sans', poster }) {
  const font = FONT_CSS[fontFamily] || FONT_CSS['fira-sans']
  return (
    <div className="grid grid-cols-2 gap-2" role="radiogroup" aria-label="Estilo da legenda">
      {STYLE_OPTIONS.map(s => {
        const on = value === s.value
        return (
          <button
            key={s.value}
            type="button"
            role="radio"
            aria-checked={on}
            title={s.hint}
            disabled={disabled}
            onClick={() => onChange(s.value)}
            className={cx(
              'pv-tile group text-left rounded-[12px] p-1 transition-[background-color,box-shadow] duration-200',
              on ? 'bg-accent-soft shadow-[0_0_0_1.5px_var(--c-accent)]' : 'hover:bg-raised',
              'disabled:opacity-40 disabled:cursor-not-allowed',
            )}
          >
            <span className="relative block h-[58px] rounded-[9px] overflow-hidden bg-[#141416] shadow-[inset_0_0_0_0.5px_rgb(255_255_255/0.08)]">
              {poster
                ? <img src={poster} alt="" className="absolute inset-0 w-full h-full object-cover object-[50%_30%] opacity-70" draggable={false} />
                : <span className="absolute inset-0 bg-[radial-gradient(120%_90%_at_50%_0%,#3a3a40_0%,#18181b_70%)]" />}
              <span className="absolute inset-0 bg-[linear-gradient(to_top,rgb(0_0_0/0.55),transparent_70%)]" />
              <span className="absolute inset-x-0 bottom-2.5 flex justify-center text-[14px] leading-none">
                <StylePreview style={s.value} highlight={highlight} base={base} font={font} />
              </span>
            </span>
            <span className="flex items-center justify-between gap-1 px-1 pt-1.5 pb-0.5">
              <span className={cx('text-[12.5px] leading-tight truncate', on ? 'font-semibold text-ink' : 'text-ink-2')}>{s.label}</span>
              {on && <Check size={13} className="shrink-0 text-accent-text" />}
            </span>
          </button>
        )
      })}
    </div>
  )
}

export function Section({ title, open, onToggle, children, first }) {
  return (
    <section className={cx('px-4', !first && 'shadow-[inset_0_0.5px_0_var(--c-line)]')}>
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex items-center w-full h-10 gap-2 text-left text-ink-3 hover:text-ink-2 transition-colors"
      >
        <span className="flex-1 truncate text-[11.5px] font-semibold uppercase tracking-[0.08em]">{title}</span>
        <ChevronDown size={15} className={cx('shrink-0 transition-transform duration-300 ease-[var(--ease-soft)]', !open && '-rotate-90')} />
      </button>
      <div
        className="grid transition-[grid-template-rows,opacity] duration-300 ease-[var(--ease-soft)]"
        style={{ gridTemplateRows: open ? '1fr' : '0fr', opacity: open ? 1 : 0 }}
        inert={!open}
      >
        <div className="min-h-0 overflow-clip">
          <div className="flex flex-col gap-4 pt-1 pb-4">{children}</div>
        </div>
      </div>
    </section>
  )
}

function Presets({ presets, onLoad, onDelete, onSave }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const btn = useRef(null)
  const close = useCallback(() => setOpen(false), [])
  return (
    <>
      <span ref={btn} className="inline-flex">
        <Button size="xs" variant="key" className="rounded-[10px]" onClick={() => setOpen(v => !v)} aria-expanded={open}>
          <Bookmark size={14} /> Presets{presets.length > 0 && <span className="tnum text-ink-3">{presets.length}</span>}
        </Button>
      </span>
      <Popover anchorRef={btn} open={open} onClose={close} width={260} align="end">
        {presets.length === 0 ? (
          <p className="px-2.5 py-2 text-[12.5px] leading-snug text-ink-3">Nenhum preset salvo. Salve os ajustes atuais para reutilizar depois.</p>
        ) : presets.map((p, i) => (
          <div key={i} className="group flex items-center gap-1 rounded-[10px] hover:bg-raised">
            <button type="button" onClick={() => { onLoad(i); setOpen(false) }} className="flex-1 h-9 px-2.5 text-left text-[13.5px] truncate">{p.name}</button>
            <IconButton size={28} label={`Remover preset ${p.name}`} className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100 mr-1" onClick={() => onDelete(i)}><Trash2 size={14} /></IconButton>
          </div>
        ))}
        <form className="flex gap-1.5 p-1 pt-2 mt-1 shadow-[inset_0_0.5px_0_var(--c-line-2)]" onSubmit={(e) => { e.preventDefault(); if (name.trim()) { onSave(name.trim()); setName('') } }}>
          <TextInput placeholder="Nome do preset" aria-label="Nome do novo preset" value={name} onChange={(e) => setName(e.target.value)} />
          <Button variant="key-accent" size="field" className="!px-0 w-10 shrink-0" aria-label="Salvar ajustes atuais como preset" title="Salvar ajustes atuais como preset" type="submit" disabled={!name.trim()}><Plus size={17} /></Button>
        </form>
      </Popover>
    </>
  )
}

const TABS = [
  { value: 'subtitle', label: 'Legenda', icon: Captions },
  { value: 'processing', label: 'Processo', icon: Cpu },
  { value: 'effects', label: 'Efeitos', icon: Wand2 },
]

const RESET_KEYS = {
  subtitle: ['font_size', 'subtitle_style', 'highlight_color', 'base_color', 'text_margin_bottom'],
  processing: ['max_cuts', 'whisper_model', 'detect_method'],
  effects: ['crop_vertical', 'zoom_dinamico', 'fade_transition', 'bg_music_volume'],
}

function readJSON(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback } catch { return fallback }
}

export default function ConfigPanel({ config, defaults, onUpdate, disabled }) {
  const [tab, setTab] = useState(() => {
    const t = localStorage.getItem('ft-config-tab')
    return TABS.some(x => x.value === t) ? t : 'subtitle'
  })
  const [closed, setClosed] = useState(() => readJSON('ft-folds', {}))
  const [presets, setPresets] = useState(() => readJSON('dcb-presets', []))
  const [savedFlash, setSavedFlash] = useState(false)

  function chooseTab(t) { setTab(t); localStorage.setItem('ft-config-tab', t) }
  function fold(id) {
    return {
      open: !closed[id],
      onToggle: () => setClosed(prev => {
        const next = { ...prev, [id]: !prev[id] }
        localStorage.setItem('ft-folds', JSON.stringify(next))
        return next
      }),
    }
  }
  const set = (key) => (value) => onUpdate({ [key]: value })

  function handleReset(section) {
    if (!defaults) return
    const resetObj = {}
    RESET_KEYS[section]?.forEach(k => { if (defaults[k] !== undefined) resetObj[k] = defaults[k] })
    onUpdate(resetObj)
  }

  function persist(next) { setPresets(next); localStorage.setItem('dcb-presets', JSON.stringify(next)) }

  if (!config || !defaults) {
    return (
      <div className="px-3 pt-4 flex flex-col gap-3" aria-busy="true">
        <div className="h-5 w-28 rounded-full skeleton" />
        <div className="h-9 rounded-[10px] skeleton" />
        <div className="h-72 rounded-[18px] skeleton" />
      </div>
    )
  }

  const tabLabel = TABS.find(t => t.value === tab)?.label.toLowerCase()

  return (
    <div className="flex flex-col gap-3 px-3 pt-4 pb-6">
      <div className="flex items-start justify-between gap-2 px-1">
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold leading-tight tracking-[-0.01em]">Ajustes padrão</h2>
          <p className="mt-0.5 text-[12.5px] text-ink-3 flex items-center gap-1 truncate">
            {savedFlash ? <><Check size={12} className="text-success" /> Preset aplicado</> : 'Para os próximos cortes'}
          </p>
        </div>
        <Presets
          presets={presets}
          onLoad={(i) => { if (presets[i]?.config) { onUpdate(presets[i].config); setSavedFlash(true); setTimeout(() => setSavedFlash(false), 1800) } }}
          onDelete={(i) => persist(presets.filter((_, j) => j !== i))}
          onSave={(name) => persist([...presets, { name, config: { ...config } }])}
        />
      </div>

      <Rail options={TABS} value={tab} onChange={chooseTab} label="Grupos de ajustes" idPrefix="cfg" />

      <div
        key={tab}
        role="tabpanel"
        id={`cfg-panel-${tab}`}
        aria-labelledby={`cfg-tab-${tab}`}
        className="bg-surface rounded-[18px] shadow-[0_0_0_0.5px_var(--c-line),var(--shadow-card)] anim-rise"
      >
        {tab === 'subtitle' && (
          <>
            <Section first title="Estilo" {...fold('style')}>
              <StyleTiles value={config.subtitle_style} onChange={set('subtitle_style')} disabled={disabled} highlight={config.highlight_color} base={config.base_color} fontFamily={config.font_family} />
            </Section>
            <Section title="Texto" {...fold('text')}>
              <Field label="Tamanho da fonte" hint="px">
                <Slider label="Tamanho da fonte" min={20} max={100} value={config.font_size} onChange={set('font_size')} disabled={disabled} />
              </Field>
              <Field label="Margem inferior" hint="px">
                <Slider label="Margem inferior" min={40} max={400} value={config.text_margin_bottom} onChange={set('text_margin_bottom')} disabled={disabled} />
              </Field>
            </Section>
            <Section title="Cores" {...fold('colors')}>
              <div className="grid grid-cols-2 gap-2">
                <ColorSwatch label="Destaque" value={config.highlight_color} onChange={set('highlight_color')} disabled={disabled} />
                <ColorSwatch label="Base" value={config.base_color} onChange={set('base_color')} disabled={disabled} />
              </div>
            </Section>
          </>
        )}

        {tab === 'processing' && (
          <>
            <Section first title="Cortes" {...fold('cuts')}>
              <Field label="Máximo de cortes por live">
                <Slider label="Máximo de cortes" min={1} max={20} value={config.max_cuts} onChange={set('max_cuts')} disabled={disabled} />
              </Field>
            </Section>
            <Section title="Modelos" {...fold('models')}>
              <Field label="Transcrição" htmlFor="cfg-whisper">
                <Select id="cfg-whisper" value={config.whisper_model} onChange={(e) => set('whisper_model')(e.target.value)} disabled={disabled}>
                  <option value="parakeet">Parakeet TDT (recomendado)</option>
                  <option value="small">Whisper Small</option>
                  <option value="medium">Whisper Medium (lento)</option>
                  <option value="large">Whisper Large (mais lento)</option>
                </Select>
              </Field>
              <Field label="Detecção de momentos" htmlFor="cfg-detect">
                <Select id="cfg-detect" value={config.detect_method} onChange={(e) => set('detect_method')(e.target.value)} disabled={disabled}>
                  <option value="ia">IA (Ollama ou OpenAI)</option>
                  <option value="heuristicas">Heurísticas</option>
                  <option value="ambos">IA + heurísticas</option>
                </Select>
              </Field>
            </Section>
          </>
        )}

        {tab === 'effects' && (
          <>
            <Section first title="Imagem" {...fold('image')}>
              <Field inline label="Recorte vertical 9:16" htmlFor="cfg-crop">
                <Toggle id="cfg-crop" checked={config.crop_vertical} onChange={set('crop_vertical')} disabled={disabled} />
              </Field>
              <Field inline label="Zoom dinâmico" htmlFor="cfg-zoom">
                <Toggle id="cfg-zoom" checked={config.zoom_dinamico} onChange={set('zoom_dinamico')} disabled={disabled} />
              </Field>
            </Section>
            <Section title="Transição e áudio" {...fold('audio')}>
              <Field label="Fade de entrada e saída" hint={`${(config.fade_transition || 0).toFixed(1)} s`}>
                <Slider label="Fade" min={0} max={1.5} step={0.1} value={Number((config.fade_transition || 0).toFixed(1))} onChange={set('fade_transition')} disabled={disabled} />
              </Field>
              <Field label="Volume da música" hint={`${Math.round((config.bg_music_volume || 0) * 100)}%`}>
                <Slider label="Volume da música" min={0} max={50} value={Math.round((config.bg_music_volume || 0) * 100)} onChange={(v) => set('bg_music_volume')(v / 100)} disabled={disabled} />
              </Field>
            </Section>
          </>
        )}

        <div className="px-4 pt-1 pb-4">
          <Button variant="key" size="field" className="w-full" onClick={() => handleReset(tab)} disabled={disabled}>
            <RotateCcw size={15} /> Restaurar {tabLabel}
          </Button>
        </div>
      </div>
    </div>
  )
}
