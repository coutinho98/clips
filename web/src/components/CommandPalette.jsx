import { useState, useEffect, useRef, useMemo } from 'react'
import { cx } from '../cx'
import { Search, Film, Scissors, MonitorPlay, PanelLeft, Keyboard, Sun, Moon, RefreshCw, RotateCcw } from 'lucide-react'
import { Sheet, Kbd } from '../ui'
import { fmtTime } from '../tags'

export default function CommandPalette({
  cuts, theme, hasEditor, onNavigate, onEditCut, onToggleSidebar, onShowShortcuts,
  onToggleTheme, onReloadConfig, onResetConfig, onClose,
}) {
  const [query, setQuery] = useState('')
  const [selectedIdx, setSelectedIdx] = useState(0)
  const inputRef = useRef(null)
  const resultsRef = useRef(null)

  useEffect(() => { inputRef.current?.focus() }, [])

  const commands = useMemo(() => {
    const base = [
      { id: 'nav-import', group: 'Ir para', label: 'Importar', icon: Film, hint: '1', action: () => onNavigate('import') },
      { id: 'nav-cuts', group: 'Ir para', label: 'Cortes', icon: Scissors, hint: '2', action: () => onNavigate('cuts') },
      ...(hasEditor ? [{ id: 'nav-editor', group: 'Ir para', label: 'Editor', icon: MonitorPlay, hint: '3', action: () => onNavigate('editor') }] : []),
      { id: 'act-theme', group: 'Ações', label: theme === 'dark' ? 'Usar tema claro' : 'Usar tema escuro', icon: theme === 'dark' ? Sun : Moon, action: onToggleTheme },
      { id: 'act-sidebar', group: 'Ações', label: 'Mostrar ou esconder ajustes', icon: PanelLeft, hint: 'B', action: onToggleSidebar },
      { id: 'act-reload', group: 'Ações', label: 'Recarregar ajustes do servidor', icon: RefreshCw, action: onReloadConfig },
      { id: 'act-reset', group: 'Ações', label: 'Restaurar ajustes padrão', icon: RotateCcw, action: onResetConfig },
      { id: 'act-shortcuts', group: 'Ações', label: 'Atalhos de teclado', icon: Keyboard, hint: 'Ctrl /', action: onShowShortcuts },
    ]
    const q = query.toLowerCase()
    const cutResults = q
      ? cuts.filter(c => (c.titulo || '').toLowerCase().includes(q)).slice(0, 8).map(c => ({
          id: `cut-${c.arquivo}`, group: 'Cortes', label: c.titulo || c.arquivo, thumb: `/api/cuts/${encodeURIComponent(c.arquivo)}/thumb`,
          hint: c.duracao ? fmtTime(c.duracao) : '', action: () => onEditCut(c),
        }))
      : []
    return [...(q ? base.filter(c => c.label.toLowerCase().includes(q)) : base), ...cutResults]
  }, [query, cuts, theme, hasEditor, onNavigate, onEditCut, onToggleSidebar, onShowShortcuts, onToggleTheme, onReloadConfig, onResetConfig])

  function onKeyDown(e) {
    if (e.key === 'ArrowDown') { e.preventDefault(); setSelectedIdx(i => Math.min(i + 1, commands.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setSelectedIdx(i => Math.max(i - 1, 0)) }
    else if (e.key === 'Enter') { e.preventDefault(); commands[selectedIdx]?.action() }
  }

  useEffect(() => {
    resultsRef.current?.querySelector(`[data-idx="${selectedIdx}"]`)?.scrollIntoView({ block: 'nearest' })
  }, [selectedIdx])

  const groups = []
  commands.forEach((c, idx) => {
    let g = groups.find(x => x.name === c.group)
    if (!g) { g = { name: c.group, items: [] }; groups.push(g) }
    g.items.push({ ...c, idx })
  })

  return (
    <Sheet onClose={onClose} className="max-w-[620px]" label="Buscar">
      <div className="flex items-center gap-3 px-5 h-14 shadow-[inset_0_-0.5px_0_var(--c-line-2)]">
        <Search size={18} className="text-ink-3 shrink-0" />
        <input
          ref={inputRef}
          type="text"
          role="combobox"
          aria-expanded="true"
          aria-controls="palette-results"
          aria-activedescendant={commands[selectedIdx] ? `cmd-${commands[selectedIdx].id}` : undefined}
          placeholder="Buscar ações e cortes"
          value={query}
          onChange={(e) => { setQuery(e.target.value); setSelectedIdx(0) }}
          onKeyDown={onKeyDown}
          className="flex-1 bg-transparent outline-none text-[16px] text-ink placeholder:text-ink-3"
        />
        <Kbd>Esc</Kbd>
      </div>
      <div id="palette-results" role="listbox" ref={resultsRef} className="max-h-[52vh] overflow-y-auto p-2">
        {commands.length === 0 ? (
          <div className="py-10 text-center text-[13px] text-ink-3">Nada encontrado para "{query}"</div>
        ) : groups.map(g => (
          <div key={g.name} className="mb-1">
            <div className="px-3 pt-2 pb-1 text-[12px] font-medium text-ink-3">{g.name}</div>
            {g.items.map(c => {
              const on = c.idx === selectedIdx
              return (
                <div
                  key={c.id}
                  id={`cmd-${c.id}`}
                  role="option"
                  aria-selected={on}
                  data-idx={c.idx}
                  onClick={c.action}
                  onMouseMove={() => setSelectedIdx(c.idx)}
                  className={cx('flex items-center gap-3 h-10 px-3 rounded-[10px] cursor-pointer text-[14px]', on ? 'bg-accent text-accent-ink' : 'text-ink')}
                >
                  {c.thumb
                    ? <img src={c.thumb} alt="" className="w-[18px] h-[32px] rounded-[4px] object-cover shrink-0 -my-1" />
                    : <c.icon size={17} className={cx('shrink-0', on ? '' : 'text-ink-2')} />}
                  <span className="flex-1 truncate">{c.label}</span>
                  {c.hint && <span className={cx('text-[12px] tnum', on ? 'opacity-70' : 'text-ink-3')}>{c.hint}</span>}
                </div>
              )
            })}
          </div>
        ))}
      </div>
      <div className="flex items-center gap-4 px-5 h-10 shadow-[inset_0_0.5px_0_var(--c-line-2)] text-[12px] text-ink-3">
        <span className="flex items-center gap-1.5"><Kbd>↑</Kbd><Kbd>↓</Kbd> navegar</span>
        <span className="flex items-center gap-1.5"><Kbd>Enter</Kbd> abrir</span>
      </div>
    </Sheet>
  )
}
