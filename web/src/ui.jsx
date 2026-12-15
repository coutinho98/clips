import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { ChevronDown, Loader2 } from 'lucide-react'

import { cx } from './cx'

/* ── Brand ─────────────────────────────────────────────────────── */
export function Mark({ size = 18 }) {
  return (
    <svg width={size * 0.64} height={size} viewBox="7 2 18 28" aria-hidden="true">
      <rect x="7" y="2" width="18" height="28" rx="5" fill="var(--c-accent)" />
      <rect x="10.5" y="19" width="11" height="2.6" rx="1.3" fill="var(--c-accent-ink)" />
      <rect x="12.5" y="23.4" width="7" height="2.6" rx="1.3" fill="var(--c-accent-ink)" fillOpacity="0.55" />
    </svg>
  )
}

/* ── Buttons ───────────────────────────────────────────────────── */
const PILL = 'rounded-full active:scale-[0.98] disabled:active:scale-100'
const BTN_VARIANTS = {
  key: 'key3d key-fill rounded-[12px]',
  'key-accent': 'key3d key-accent rounded-[12px]',
  primary: 'bg-accent text-accent-ink hover:bg-accent-hover active:brightness-95 shadow-[0_1px_2px_rgb(0_0_0/0.25),inset_0_0.5px_0_rgb(255_255_255/0.35)]',
  secondary: 'bg-raised text-ink hover:bg-raised-2 hairline',
  ghost: 'text-ink-2 hover:text-ink hover:bg-raised',
  danger: 'text-danger hover:bg-[color-mix(in_srgb,var(--c-danger)_14%,transparent)]',
}
const BTN_SIZES = {
  xs: 'h-8 px-3 text-[12.5px] gap-1.5',
  sm: 'h-7 px-3 text-[12px] gap-1.5',
  md: 'h-8 px-3.5 text-[13px] gap-2',
  lg: 'h-10 px-5 text-[14px] gap-2',
  field: 'h-10 px-4 text-[13.5px] gap-2',
}

export function Button({ children, variant = 'secondary', size = 'md', className = '', loading = false, ...props }) {
  return (
    <button
      className={cx(
        'inline-flex items-center justify-center font-semibold whitespace-nowrap select-none',
        !variant.startsWith('key') && 'transition-[background-color,color,transform,box-shadow] duration-150 ease-out',
        !variant.startsWith('key') && PILL,
        'disabled:opacity-40 disabled:cursor-not-allowed',
        BTN_VARIANTS[variant], BTN_SIZES[size], className,
      )}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading && <Spinner size={size === 'lg' ? 16 : 14} />}
      {children}
    </button>
  )
}

export function IconButton({ children, label, size = 30, active = false, className = '', ...props }) {
  return (
    <button
      aria-label={label}
      title={label}
      className={cx(
        'inline-flex items-center justify-center rounded-full shrink-0 transition-colors duration-150',
        active ? 'bg-accent-soft text-accent-text' : 'text-ink-2 hover:text-ink hover:bg-raised',
        'disabled:opacity-35 disabled:cursor-not-allowed disabled:hover:bg-transparent',
        className,
      )}
      style={{ width: size, height: size }}
      {...props}
    >
      {children}
    </button>
  )
}

/* ── Segmented control ─────────────────────────────────────────── */
export function Segmented({ options, value, onChange, size = 'md', className = '', label }) {
  const h = size === 'sm' ? 'h-7 text-[12px]' : size === 'lg' ? 'h-9 text-[13px]' : 'h-8 text-[13px]'
  return (
    <div role="tablist" aria-label={label} className={cx('inline-flex p-0.5 rounded-full bg-raised hairline', className)}>
      {options.map(o => {
        const on = o.value === value
        return (
          <button
            key={o.value}
            role="tab"
            aria-selected={on}
            disabled={o.disabled}
            title={o.title}
            onClick={() => onChange(o.value)}
            className={cx(
              'relative inline-flex items-center justify-center gap-1.5 rounded-full font-medium px-3 transition-[background-color,color,box-shadow] duration-200 ease-out',
              h,
              on ? 'bg-surface text-ink shadow-[0_1px_3px_rgb(0_0_0/0.18),0_0_0_0.5px_var(--c-line-2)]' : 'text-ink-2 hover:text-ink',
              'disabled:opacity-35 disabled:cursor-not-allowed',
            )}
          >
            {o.icon && <o.icon size={14} strokeWidth={2} />}
            {o.label && <span className={o.compact ? 'max-md:sr-only' : undefined}>{o.label}</span>}
            {o.badge != null && (
              <span className={cx('tnum text-[11px] font-semibold rounded-full px-1.5 leading-[18px] min-w-[18px]', on ? 'bg-accent text-accent-ink' : 'bg-raised-2 text-ink-2')}>{o.badge}</span>
            )}
          </button>
        )
      })}
    </div>
  )
}

/* ── Chips ─────────────────────────────────────────────────────── */
export function Chip({ active, onClick, dot, children, count, disabled, className = '', title }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={title}
      aria-pressed={active}
      className={cx(
        'inline-flex items-center gap-1.5 h-7 px-3 rounded-full text-[12px] font-medium transition-colors duration-150',
        active ? 'text-ink' : 'text-ink-2 hover:text-ink bg-raised hover:bg-raised-2 hairline',
        'disabled:opacity-40 disabled:cursor-not-allowed',
        className,
      )}
      style={active ? {
        background: dot ? `color-mix(in srgb, ${dot} 20%, transparent)` : 'var(--c-accent-soft)',
        boxShadow: `0 0 0 0.5px ${dot ? `color-mix(in srgb, ${dot} 55%, transparent)` : 'var(--c-accent)'}`,
      } : undefined}
    >
      {dot && <span className="w-2 h-2 rounded-full shrink-0" style={{ background: dot }} />}
      {children}
      {count != null && count > 0 && <span className="tnum text-[11px] text-ink-3">{count}</span>}
    </button>
  )
}

/* ── Rail: tabs with a sliding thumb ───────────────────────────── */
export function Rail({ options, value, onChange, label, idPrefix = 'rail' }) {
  const i = Math.max(0, options.findIndex(o => o.value === value))
  const refs = useRef([])
  function onKeyDown(e) {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const next = (i + d + options.length) % options.length
    onChange(options[next].value)
    refs.current[next]?.focus()
  }
  return (
    <div role="tablist" aria-label={label} className="rail" style={{ '--i': i, '--n': options.length }} onKeyDown={onKeyDown}>
      <span className="rail-thumb" aria-hidden="true" />
      {options.map((o, k) => {
        const on = k === i
        return (
          <button
            key={o.value}
            ref={el => { refs.current[k] = el }}
            type="button"
            role="tab"
            id={`${idPrefix}-tab-${o.value}`}
            aria-selected={on}
            aria-controls={`${idPrefix}-panel-${o.value}`}
            tabIndex={on ? 0 : -1}
            onClick={() => onChange(o.value)}
            className={cx('rail-btn', on ? 'text-ink' : 'text-ink-3 hover:text-ink')}
          >
            {o.icon && <o.icon size={16} strokeWidth={2} className="shrink-0" />}
            <span className="truncate">{o.label}</span>
          </button>
        )
      })}
    </div>
  )
}

/* ── Form controls ─────────────────────────────────────────────── */
export function Field({ label, hint, children, inline = false, htmlFor }) {
  if (inline) {
    return (
      <div className="flex items-center justify-between gap-3 min-h-8">
        <label htmlFor={htmlFor} className="text-[13px] text-ink">{label}</label>
        {children}
      </div>
    )
  }
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={htmlFor} className="text-[13px] text-ink">{label}</label>
        {hint && <span className="text-[12px] text-ink-3 tnum">{hint}</span>}
      </div>
      {children}
    </div>
  )
}

export function TextInput({ className = '', ...props }) {
  return (
    <input
      className={cx(
        'field w-full h-10 px-3.5 rounded-[12px] text-[13.5px] text-ink placeholder:text-ink-3 outline-none',
        'transition-shadow duration-200 focus:shadow-[inset_0_0_0_0.5px_var(--c-line),0_0_0_2px_color-mix(in_srgb,var(--c-accent)_45%,transparent)]',
        'disabled:opacity-40',
        className,
      )}
      {...props}
    />
  )
}

export function Select({ className = '', children, ...props }) {
  return (
    <div className={cx('relative', className)}>
      <select
        className={cx(
          'field w-full h-10 pl-3.5 pr-9 rounded-[12px] text-[13.5px] text-ink outline-none appearance-none cursor-pointer',
          'transition-shadow duration-200 focus:shadow-[inset_0_0_0_0.5px_var(--c-line),0_0_0_2px_color-mix(in_srgb,var(--c-accent)_45%,transparent)]',
          'disabled:opacity-40 disabled:cursor-not-allowed',
        )}
        {...props}
      >
        {children}
      </select>
      <ChevronDown size={15} className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-3 pointer-events-none" />
    </div>
  )
}

export function Slider({ value, min, max, step = 1, onChange, disabled, format, label, id }) {
  const pct = max > min ? ((value - min) / (max - min)) * 100 : 0
  return (
    <div className="flex items-center gap-3">
      <input
        id={id}
        type="range"
        aria-label={label}
        className="flex-1 min-w-0"
        min={min} max={max} step={step} value={value}
        style={{ '--fill': `${pct}%` }}
        onChange={(e) => onChange(Number(e.target.value))}
        disabled={disabled}
      />
      <input
        type="number"
        aria-label={label ? `${label} (valor)` : undefined}
        className="field w-14 h-8 rounded-[10px] text-center text-[12.5px] tnum text-ink outline-none transition-shadow duration-200 focus:shadow-[inset_0_0_0_0.5px_var(--c-line),0_0_0_2px_color-mix(in_srgb,var(--c-accent)_45%,transparent)] disabled:opacity-40"
        min={min} max={max} step={step}
        value={format ? format(value) : value}
        onChange={(e) => {
          const n = Number(e.target.value)
          if (!Number.isNaN(n)) onChange(Math.max(min, Math.min(max, n)))
        }}
        disabled={disabled}
      />
    </div>
  )
}

export function Toggle({ checked, onChange, disabled, label, id }) {
  return (
    <button
      id={id}
      type="button"
      role="switch"
      aria-checked={!!checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cx(
        'relative w-[34px] h-[20px] rounded-full shrink-0 transition-colors duration-200 ease-out',
        checked ? 'bg-accent' : 'bg-raised-2',
        'disabled:opacity-40 disabled:cursor-not-allowed',
      )}
    >
      <span
        className="absolute top-[2px] left-[2px] w-4 h-4 rounded-full bg-white shadow-[0_1px_3px_rgb(0_0_0/0.35)] transition-transform duration-200 ease-[cubic-bezier(0.16,1,0.3,1)]"
        style={{ transform: checked ? 'translateX(14px)' : 'none' }}
      />
    </button>
  )
}

export function ColorSwatch({ label, value, onChange, disabled }) {
  return (
    <label className={cx('field flex items-center gap-2.5 h-11 pl-2 pr-3 rounded-[12px] cursor-pointer transition-[filter] hover:brightness-110', disabled && 'opacity-40 cursor-not-allowed')}>
      <span className="relative w-6 h-6 rounded-full overflow-hidden shrink-0 shadow-[0_0_0_0.5px_var(--c-line-2)]" style={{ background: value }}>
        <input type="color" value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)} className="absolute inset-0 w-full h-full opacity-0" aria-label={label} />
      </span>
      <span className="flex flex-col leading-tight">
        <span className="text-[12px] text-ink">{label}</span>
        <span className="text-[11px] text-ink-3 tnum uppercase">{value}</span>
      </span>
    </label>
  )
}

export function Spinner({ size = 14, className = '' }) {
  return <Loader2 size={size} className={cx('animate-spin', className)} aria-hidden="true" />
}

export function Kbd({ children, className = '' }) {
  return (
    <kbd className={cx('inline-flex items-center justify-center min-w-5 h-5 px-1.5 rounded-[5px] bg-raised-2 text-ink-2 shadow-[inset_0_-0.5px_0_var(--c-line-2)]', className)}>
      {children}
    </kbd>
  )
}

/* ── Overlays ──────────────────────────────────────────────────── */
/** Popover anchored to an element via fixed positioning (escapes overflow). */
export function Popover({ anchorRef, open, onClose, children, align = 'end', width = 220 }) {
  const [pos, setPos] = useState(null)
  const ref = useRef(null)

  useLayoutEffect(() => {
    if (!open || !anchorRef.current) return
    const r = anchorRef.current.getBoundingClientRect()
    const left = align === 'end' ? r.right - width : r.left
    const top = r.bottom + 6
    const maxTop = window.innerHeight - 16
    setPos({ left: Math.max(8, Math.min(left, window.innerWidth - width - 8)), top: Math.min(top, maxTop) })
  }, [open, anchorRef, align, width])

  useEffect(() => {
    if (!open) return
    function onDown(e) {
      if (ref.current?.contains(e.target) || anchorRef.current?.contains(e.target)) return
      onClose()
    }
    function onKey(e) { if (e.key === 'Escape') onClose() }
    window.addEventListener('mousedown', onDown)
    window.addEventListener('keydown', onKey)
    return () => { window.removeEventListener('mousedown', onDown); window.removeEventListener('keydown', onKey) }
  }, [open, onClose, anchorRef])

  if (!open || !pos) return null
  return createPortal(
    <div ref={ref} className="fixed z-[900] glass rounded-[14px] p-1.5 pop anim-sheet" style={{ left: pos.left, top: pos.top, width }}>
      {children}
    </div>,
    document.body,
  )
}

export function MenuItem({ icon: Icon, children, hint, onClick, active, danger }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cx(
        'w-full flex items-center gap-2.5 h-8 px-2.5 rounded-[8px] text-[13px] text-left transition-colors',
        danger ? 'text-danger hover:bg-[color-mix(in_srgb,var(--c-danger)_14%,transparent)]' : 'text-ink hover:bg-accent hover:text-accent-ink',
        active && 'font-semibold',
      )}
    >
      {Icon && <Icon size={15} className="shrink-0 opacity-80" />}
      <span className="flex-1 truncate">{children}</span>
      {hint && <span className="text-[12px] opacity-60 tnum">{hint}</span>}
    </button>
  )
}

export function Sheet({ onClose, children, className = '', top = '14vh', label }) {
  useEffect(() => {
    function onKey(e) { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return createPortal(
    <div className="fixed inset-0 z-[1000] flex items-start justify-center anim-fade" style={{ background: 'var(--c-scrim)', paddingTop: top }} onMouseDown={onClose}>
      <div role="dialog" aria-modal="true" aria-label={label} className={cx('glass rounded-[18px] pop anim-sheet w-[92%] overflow-hidden', className)} onMouseDown={(e) => e.stopPropagation()}>
        {children}
      </div>
    </div>,
    document.body,
  )
}
