import { useState, useEffect, useCallback, useRef } from 'react'
import { cx } from '../cx'
import {
  Play, Pause, Pencil, Download, Tag, Search, Copy, Film, Check,
  LayoutGrid, Rows3, ArrowDown, ArrowUp, Library, X,
} from 'lucide-react'
import { Segmented, Chip, Button, IconButton, Popover, MenuItem, Spinner } from '../ui'
import { TAGS, tagColor, fmtTime, prettyFolderName, isKnownTag } from '../tags'

const thumbUrl = (c) => `/api/cuts/${encodeURIComponent(c.arquivo)}/thumb`
const videoUrl = (arquivo) => `/api/cuts/${encodeURIComponent(arquivo)}`

function groupByFolder(cuts) {
  const groups = {}
  const order = []
  for (const cut of cuts) {
    const key = cut.pasta || ''
    if (!groups[key]) { groups[key] = []; order.push(key) }
    groups[key].push(cut)
  }
  return { groups, order }
}

function TagMenu({ cut, onToggleTag, anchorRef, open, onClose }) {
  return (
    <Popover anchorRef={anchorRef} open={open} onClose={onClose} width={200}>
      <div className="px-2.5 pt-1 pb-1.5 text-[12px] text-ink-3">Tags do corte</div>
      {TAGS.map(t => {
        const on = (cut.tags || []).includes(t.value)
        return (
          <button key={t.value} type="button" onClick={() => onToggleTag(cut, t.value)}
            className="w-full flex items-center gap-2.5 h-8 px-2.5 rounded-[8px] text-[13px] text-ink hover:bg-raised transition-colors">
            <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: t.color }} />
            <span className="flex-1 text-left">{t.value}</span>
            {on && <Check size={15} className="text-accent-text" />}
          </button>
        )
      })}
    </Popover>
  )
}

function TagDots({ tags: raw, max = 3 }) {
  const tags = (raw || []).filter(isKnownTag)
  if (!tags.length) return null
  return (
    <span className="inline-flex items-center gap-1.5 min-w-0">
      <span className="flex gap-[3px] shrink-0">
        {tags.slice(0, max).map(t => <span key={t} className="w-2 h-2 rounded-full" style={{ background: tagColor(t) }} />)}
      </span>
      <span className="truncate">{tags.join(', ')}</span>
    </span>
  )
}

function Checkbox({ checked, onChange, className = '', label }) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={checked}
      aria-label={label}
      onClick={(e) => { e.stopPropagation(); onChange() }}
      className={cx(
        'w-[22px] h-[22px] rounded-full flex items-center justify-center transition-[background-color,box-shadow,opacity] duration-150',
        checked ? 'bg-accent text-accent-ink' : 'bg-black/35 backdrop-blur-sm text-transparent shadow-[inset_0_0_0_1.5px_rgb(255_255_255/0.85)]',
        className,
      )}
    >
      <Check size={13} strokeWidth={3} />
    </button>
  )
}

function CutCard({ cut, isPlaying, isSelected, onPlay, onEdit, onDownload, onToggle, onContextMenu, onToggleTag }) {
  const [tagsOpen, setTagsOpen] = useState(false)
  const tagBtn = useRef(null)
  const closeTags = useCallback(() => setTagsOpen(false), [])
  return (
    <article className="group min-w-0 anim-rise" onContextMenu={onContextMenu}>
      <div
        className={cx(
          'relative aspect-[9/16] rounded-[16px] overflow-hidden bg-raised shadow-card transition-[box-shadow,transform] duration-200 ease-out',
          isSelected && 'shadow-[var(--shadow-card),0_0_0_2px_var(--c-accent)]',
          !isPlaying && 'group-hover:-translate-y-0.5',
        )}
      >
        {isPlaying ? (
          <video src={videoUrl(cut.arquivo)} autoPlay playsInline controls onEnded={onPlay} className="absolute inset-0 w-full h-full object-cover bg-black" />
        ) : (
          <button type="button" onClick={onPlay} aria-label={`Assistir "${cut.titulo}"`} className="absolute inset-0 w-full h-full">
            <img src={thumbUrl(cut)} alt="" loading="lazy" className="w-full h-full object-cover" onError={(e) => { e.currentTarget.style.visibility = 'hidden' }} />
            <span className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-200">
              <span className="w-12 h-12 rounded-full bg-black/45 backdrop-blur-md flex items-center justify-center shadow-[inset_0_0.5px_0_rgb(255_255_255/0.3)]">
                <Play size={20} className="text-white translate-x-px" fill="currentColor" />
              </span>
            </span>
          </button>
        )}

        {!isPlaying && (
          <>
            <div className="absolute top-2 left-2 flex gap-1 pointer-events-none">
              <span className="text-[11px] font-semibold text-white bg-black/50 backdrop-blur-md rounded-full px-2 leading-[20px]">9:16</span>
              {cut._new && <span className="text-[11px] font-semibold text-accent-ink bg-accent rounded-full px-2 leading-[20px]">Novo</span>}
            </div>
            <Checkbox checked={isSelected} onChange={onToggle} label="Selecionar corte"
              className={cx('absolute top-2 right-2', !isSelected && 'opacity-0 group-hover:opacity-100 focus-visible:opacity-100')} />
            <div className="absolute inset-x-0 bottom-0 p-2 flex items-end justify-between gap-1 pointer-events-none">
              {cut.duracao ? <span className="text-[11px] font-semibold tnum text-white bg-black/50 backdrop-blur-md rounded-full px-2 leading-[20px]">{fmtTime(cut.duracao)}</span> : <span />}
              <div className="flex gap-1 opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity duration-150 pointer-events-auto">
                {[
                  { icon: Pencil, label: 'Editar legenda', fn: onEdit },
                  { icon: Download, label: 'Baixar', fn: onDownload },
                ].map(a => (
                  <button key={a.label} type="button" aria-label={a.label} title={a.label} onClick={(e) => { e.stopPropagation(); a.fn() }}
                    className="w-8 h-8 rounded-full bg-black/50 backdrop-blur-md text-white flex items-center justify-center hover:bg-accent hover:text-accent-ink transition-colors">
                    <a.icon size={15} />
                  </button>
                ))}
                <button ref={tagBtn} type="button" aria-label="Tags" title="Tags" onClick={(e) => { e.stopPropagation(); setTagsOpen(v => !v) }}
                  className={cx('w-8 h-8 rounded-full backdrop-blur-md flex items-center justify-center transition-colors', tagsOpen ? 'bg-accent text-accent-ink' : 'bg-black/50 text-white hover:bg-accent hover:text-accent-ink')}>
                  <Tag size={15} />
                </button>
              </div>
            </div>
          </>
        )}
      </div>
      <TagMenu cut={cut} onToggleTag={onToggleTag} anchorRef={tagBtn} open={tagsOpen} onClose={closeTags} />

      <div className="pt-2.5 px-0.5">
        <h3 className="text-[13px] font-semibold leading-snug line-clamp-2" title={cut.titulo}>{cut.titulo}</h3>
        <div className="mt-1 flex items-center gap-2 text-[12px] text-ink-3 min-w-0">
          <span className="flex-1 min-w-0 flex"><TagDots tags={cut.tags} /></span>
          {cut.score != null && cut.score !== '' && <span className="shrink-0 tnum font-medium text-ink-2" title="Score viral dado pela IA">{cut.score}/10</span>}
        </div>
      </div>
    </article>
  )
}

function CutRow({ cut, isPlaying, isSelected, onPlay, onEdit, onDownload, onToggle, onContextMenu, onToggleTag }) {
  const [tagsOpen, setTagsOpen] = useState(false)
  const tagBtn = useRef(null)
  const closeTags = useCallback(() => setTagsOpen(false), [])
  return (
    <div
      className={cx('group flex items-center gap-3 h-[76px] px-3 rounded-[14px] transition-colors', isSelected ? 'bg-accent-soft' : 'hover:bg-raised')}
      onContextMenu={onContextMenu}
    >
      <button type="button" onClick={onToggle} role="checkbox" aria-checked={isSelected} aria-label="Selecionar corte"
        className={cx('w-5 h-5 rounded-full flex items-center justify-center shrink-0 transition-colors', isSelected ? 'bg-accent text-accent-ink' : 'text-transparent shadow-[inset_0_0_0_1.5px_var(--c-ink-4)] hover:shadow-[inset_0_0_0_1.5px_var(--c-ink-3)]')}>
        <Check size={12} strokeWidth={3} />
      </button>
      <button type="button" onClick={onPlay} aria-label={isPlaying ? 'Parar' : `Assistir "${cut.titulo}"`} className="relative w-[34px] h-[60px] rounded-[7px] overflow-hidden bg-raised shrink-0 shadow-[0_0_0_0.5px_var(--c-line-2)]">
        <img src={thumbUrl(cut)} alt="" loading="lazy" className="w-full h-full object-cover" />
        <span className={cx('absolute inset-0 flex items-center justify-center bg-black/40 transition-opacity', isPlaying ? 'opacity-100' : 'opacity-0 group-hover:opacity-100')}>
          {isPlaying ? <Pause size={14} className="text-white" fill="currentColor" /> : <Play size={14} className="text-white" fill="currentColor" />}
        </span>
      </button>
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-[13px] font-semibold truncate">{cut.titulo}</span>
          {cut._new && <span className="text-[11px] font-semibold text-accent-ink bg-accent rounded-full px-2 leading-[18px] shrink-0">Novo</span>}
        </div>
        <div className="mt-0.5 text-[12px] text-ink-3 min-w-0 flex"><TagDots tags={cut.tags} max={4} /></div>
      </div>
      <span className="w-12 text-right text-[12px] text-ink-2 tnum shrink-0" title="Score viral">{cut.score != null && cut.score !== '' ? `${cut.score}/10` : '—'}</span>
      <span className="w-14 text-right text-[12px] text-ink-2 tnum shrink-0">{cut.duracao ? fmtTime(cut.duracao) : '—'}</span>
      <span className="w-16 text-right text-[12px] text-ink-3 tnum shrink-0">{cut.tamanho_mb ? `${cut.tamanho_mb} MB` : '—'}</span>
      <div className="flex items-center gap-0.5 shrink-0 opacity-60 group-hover:opacity-100 transition-opacity">
        <span ref={tagBtn} className="inline-flex"><IconButton label="Tags" active={tagsOpen} onClick={() => setTagsOpen(v => !v)}><Tag size={15} /></IconButton></span>
        <IconButton label="Editar legenda" onClick={onEdit}><Pencil size={15} /></IconButton>
        <IconButton label="Baixar" onClick={onDownload}><Download size={15} /></IconButton>
      </div>
      <TagMenu cut={cut} onToggleTag={onToggleTag} anchorRef={tagBtn} open={tagsOpen} onClose={closeTags} />
    </div>
  )
}

export default function CutsPanel({ cuts, loaded = true, onEdit, onGoImport }) {
  const [playingId, setPlayingId] = useState(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState('none')
  const [sortDir, setSortDir] = useState('desc')
  const [selectedIds, setSelectedIds] = useState(new Set())
  const [contextMenu, setContextMenu] = useState(null)
  const [selectedFolder, setSelectedFolder] = useState(null)
  const [folderSearch, setFolderSearch] = useState('')
  const [viewMode, setViewMode] = useState(() => localStorage.getItem('dcb-view') || 'grid')
  const [activeTags, setActiveTags] = useState(new Set())
  const [localCuts, setLocalCuts] = useState(cuts)

  useEffect(() => { setLocalCuts(cuts) }, [cuts])

  useEffect(() => {
    if (!contextMenu) return
    const close = () => setContextMenu(null)
    window.addEventListener('mousedown', close)
    window.addEventListener('scroll', close, true)
    return () => { window.removeEventListener('mousedown', close); window.removeEventListener('scroll', close, true) }
  }, [contextMenu])

  const handleToggleTag = useCallback(async (cut, tag) => {
    const current = cut.tags || []
    const newTags = current.includes(tag) ? current.filter(t => t !== tag) : [...current, tag]
    setLocalCuts(prev => prev.map(c => c.arquivo === cut.arquivo ? { ...c, tags: newTags } : c))
    try {
      await fetch(`/api/cut/${encodeURIComponent(cut.cut_id)}/tags`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tags: newTags }),
      })
    } catch (e) { console.error('Falha ao salvar tags:', e) }
  }, [])

  function handlePlay(cut) { setPlayingId(id => id === cut.arquivo ? null : cut.arquivo) }
  function handleDownload(cut) {
    const a = document.createElement('a')
    a.href = `/api/cuts/${encodeURIComponent(cut.arquivo)}/download`
    a.download = cut.arquivo
    a.click()
  }
  function toggleSelect(id) {
    setSelectedIds(prev => { const next = new Set(prev); if (next.has(id)) next.delete(id); else next.add(id); return next })
  }
  function setView(v) { setViewMode(v); localStorage.setItem('dcb-view', v) }
  function setSort(field) {
    if (field === 'none') { setSortBy('none'); return }
    if (sortBy === field) setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    else { setSortBy(field); setSortDir('desc') }
  }
  function toggleFilterTag(tag) {
    setActiveTags(prev => { const next = new Set(prev); if (next.has(tag)) next.delete(tag); else next.add(tag); return next })
  }

  const all = localCuts || []
  const { groups, order } = groupByFolder(all)
  const filteredFolders = folderSearch
    ? order.filter(k => prettyFolderName(k).toLowerCase().includes(folderSearch.toLowerCase()))
    : order

  let displayCuts = selectedFolder !== null ? (groups[selectedFolder] || []) : all
  if (searchQuery) displayCuts = displayCuts.filter(c => (c.titulo || '').toLowerCase().includes(searchQuery.toLowerCase()))
  if (activeTags.size > 0) displayCuts = displayCuts.filter(c => (c.tags || []).some(t => activeTags.has(t)))
  if (sortBy !== 'none') {
    displayCuts = [...displayCuts].sort((a, b) => {
      let va, vb
      if (sortBy === 'score') { va = parseFloat(a.score) || 0; vb = parseFloat(b.score) || 0 }
      else if (sortBy === 'duracao') { va = a.duracao || 0; vb = b.duracao || 0 }
      else { va = (a.titulo || '').toLowerCase(); vb = (b.titulo || '').toLowerCase() }
      const cmp = va < vb ? -1 : va > vb ? 1 : 0
      return sortDir === 'asc' ? cmp : -cmp
    })
  }

  const tagCounts = {}
  for (const c of all) for (const t of (c.tags || [])) tagCounts[t] = (tagCounts[t] || 0) + 1

  const contextCut = contextMenu ? all.find(c => c.arquivo === contextMenu.arquivo) : null
  const filtersOn = searchQuery || activeTags.size > 0

  if (!loaded) {
    return (
      <div className="h-full pt-[52px] flex items-center justify-center gap-2 text-ink-3"><Spinner /> Carregando cortes</div>
    )
  }

  if (all.length === 0) {
    return (
      <div className="h-full pt-[52px] flex items-center justify-center">
        <div className="flex flex-col items-center text-center max-w-[360px] anim-rise">
          <div className="flex gap-2.5 mb-7" aria-hidden="true">
            {[-6, 0, 6].map((r, i) => (
              <div key={i} className="w-16 aspect-[9/16] rounded-[12px] bg-surface hairline shadow-card flex flex-col justify-end gap-1 p-2"
                style={{ transform: `rotate(${r}deg) translateY(${i === 1 ? -10 : 0}px)` }}>
                <div className={cx('h-1.5 rounded-full', i === 1 ? 'bg-accent' : 'bg-raised-2')} />
                <div className="h-1.5 w-2/3 mx-auto rounded-full bg-raised-2" />
              </div>
            ))}
          </div>
          <h1 className="font-display font-black text-[28px] tracking-[-0.025em] leading-tight">Nenhum corte ainda.</h1>
          <p className="mt-2 text-[14px] text-ink-2">Importe uma live e a IA separa os melhores momentos em vídeos 9:16 legendados.</p>
          <Button variant="primary" size="lg" className="mt-6" onClick={onGoImport}><Film size={16} /> Importar live</Button>
        </div>
      </div>
    )
  }

  const sortOptions = [
    { value: 'none', label: 'Recentes' },
    { value: 'score', label: 'Score' },
    { value: 'duracao', label: 'Duração' },
    { value: 'titulo', label: 'Título' },
  ].map(o => ({
    ...o,
    icon: o.value !== 'none' && sortBy === o.value ? (sortDir === 'desc' ? ArrowDown : ArrowUp) : undefined,
  }))

  return (
    <div className="flex h-full">
      {/* Lives (source list) */}
      <nav aria-label="Lives" className="max-lg:hidden w-[248px] shrink-0 h-full overflow-y-auto pt-[52px] bg-window shadow-[inset_-0.5px_0_0_var(--c-line-2)]">
        <div className="px-3 pt-4 pb-2">
          <div className="relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-3 pointer-events-none" />
            <input
              aria-label="Buscar live"
              className="w-full h-8 pl-8 pr-3 rounded-full bg-raised hairline text-[13px] outline-none placeholder:text-ink-3 focus:shadow-[0_0_0_0.5px_var(--c-accent),0_0_0_3px_var(--c-accent-soft)]"
              placeholder="Buscar live" value={folderSearch} onChange={(e) => setFolderSearch(e.target.value)}
            />
          </div>
        </div>
        <div className="px-2 pb-4 flex flex-col gap-px">
          {[{ key: null, label: 'Todos os cortes', count: all.length, icon: Library }, ...filteredFolders.map(k => ({ key: k, label: prettyFolderName(k), count: groups[k].length, cover: groups[k][0] }))].map(f => {
            const on = selectedFolder === f.key
            return (
              <button key={f.key ?? '__all'} type="button" onClick={() => setSelectedFolder(f.key)} title={f.label}
                className={cx('flex items-center gap-2.5 min-h-9 py-1.5 px-2.5 rounded-[9px] text-left text-[13px] transition-colors', on ? 'bg-accent text-accent-ink font-semibold' : 'text-ink hover:bg-raised')}>
                {f.icon
                  ? <span className="w-[18px] flex justify-center shrink-0"><f.icon size={15} className="opacity-80" /></span>
                  : <img src={thumbUrl(f.cover)} alt="" loading="lazy" className="w-[18px] h-[32px] rounded-[4px] object-cover shrink-0 shadow-[0_0_0_0.5px_var(--c-line-2)]" />}
                <span className="flex-1 line-clamp-2 leading-snug">{f.label}</span>
                <span className={cx('tnum text-[12px] shrink-0', on ? 'opacity-70' : 'text-ink-3')}>{f.count}</span>
              </button>
            )
          })}
          {filteredFolders.length === 0 && folderSearch && <p className="px-2.5 py-2 text-[12px] text-ink-3">Nenhuma live com "{folderSearch}"</p>}
        </div>
      </nav>

      {/* Library */}
      <section className="flex-1 min-w-0 h-full overflow-y-auto pt-[52px]">
        <div className="sticky top-0 z-20 glass !shadow-[inset_0_-0.5px_0_var(--c-line-2)] px-5 md:px-8 pt-5 pb-3.5">
          <div className="flex items-end gap-4 mb-3.5">
            <div className="min-w-0 flex-1">
              <h1 className="font-display font-black text-[28px] leading-none tracking-[-0.025em] truncate">
                {selectedFolder === null ? 'Cortes' : prettyFolderName(selectedFolder)}
              </h1>
              <p className="mt-1.5 text-[13px] text-ink-3 tnum">
                {displayCuts.length === all.length ? `${all.length} cortes` : `${displayCuts.length} de ${all.length} cortes`}
              </p>
            </div>
            {selectedIds.size > 0 ? (
              <div className="flex items-center gap-2 anim-fade">
                <span className="text-[13px] text-ink-2 tnum">{selectedIds.size} selecionado{selectedIds.size > 1 ? 's' : ''}</span>
                <Button size="sm" variant="ghost" onClick={() => setSelectedIds(new Set())}>Limpar</Button>
                <Button size="sm" variant="primary" onClick={() => all.filter(c => selectedIds.has(c.arquivo)).forEach(handleDownload)}>
                  <Download size={14} /> Baixar
                </Button>
              </div>
            ) : null}
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            <div className="relative w-full sm:w-[240px]">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-3 pointer-events-none" />
              <input
                aria-label="Buscar cortes"
                className="w-full h-8 pl-8 pr-8 rounded-full bg-raised hairline text-[13px] outline-none placeholder:text-ink-3 focus:shadow-[0_0_0_0.5px_var(--c-accent),0_0_0_3px_var(--c-accent-soft)]"
                placeholder="Buscar por título" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)}
              />
              {searchQuery && (
                <button aria-label="Limpar busca" onClick={() => setSearchQuery('')} className="absolute right-2 top-1/2 -translate-y-1/2 w-5 h-5 rounded-full bg-raised-2 text-ink-2 flex items-center justify-center"><X size={12} /></button>
              )}
            </div>
            <Segmented size="sm" label="Ordenar" value={sortBy} onChange={setSort} options={sortOptions} />
            <div className="flex-1" />
            <Segmented size="sm" label="Visualização" value={viewMode} onChange={setView} options={[
              { value: 'grid', icon: LayoutGrid, title: 'Grade' },
              { value: 'list', icon: Rows3, title: 'Lista' },
            ]} />
          </div>

          <div className="mt-3 flex items-center gap-1.5 flex-wrap">
            {TAGS.map(t => (
              <Chip key={t.value} dot={t.color} active={activeTags.has(t.value)} count={tagCounts[t.value]} onClick={() => toggleFilterTag(t.value)}>{t.value}</Chip>
            ))}
            {activeTags.size > 0 && (
              <button className="ml-1 text-[12px] font-medium text-accent-text hover:underline underline-offset-4" onClick={() => setActiveTags(new Set())}>Limpar filtros</button>
            )}
          </div>
        </div>

        <div className="px-5 md:px-8 pt-6 pb-12">
          {displayCuts.length === 0 ? (
            <div className="flex flex-col items-center text-center py-20 anim-fade">
              <Search size={28} className="text-ink-4 mb-3" />
              <div className="text-[15px] font-semibold">Nada encontrado</div>
              <p className="mt-1 text-[13px] text-ink-2">Nenhum corte combina com {filtersOn ? 'a busca e os filtros' : 'esta live'}.</p>
              {filtersOn && <Button size="sm" className="mt-4" onClick={() => { setSearchQuery(''); setActiveTags(new Set()) }}>Limpar busca e filtros</Button>}
            </div>
          ) : viewMode === 'grid' ? (
            <div className="grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] md:grid-cols-[repeat(auto-fill,minmax(172px,1fr))] gap-x-4 md:gap-x-5 gap-y-7">
              {displayCuts.map(cut => (
                <CutCard key={cut.arquivo} cut={cut}
                  isPlaying={playingId === cut.arquivo} isSelected={selectedIds.has(cut.arquivo)}
                  onPlay={() => handlePlay(cut)} onEdit={() => onEdit(cut)} onDownload={() => handleDownload(cut)}
                  onToggle={() => toggleSelect(cut.arquivo)}
                  onContextMenu={(e) => { e.preventDefault(); setContextMenu({ x: e.clientX, y: e.clientY, arquivo: cut.arquivo }) }}
                  onToggleTag={handleToggleTag} />
              ))}
            </div>
          ) : (
            <div className="flex flex-col gap-0.5 max-w-[1100px]">
              {displayCuts.map(cut => (
                <CutRow key={cut.arquivo} cut={cut}
                  isPlaying={playingId === cut.arquivo} isSelected={selectedIds.has(cut.arquivo)}
                  onPlay={() => handlePlay(cut)} onEdit={() => onEdit(cut)} onDownload={() => handleDownload(cut)}
                  onToggle={() => toggleSelect(cut.arquivo)}
                  onContextMenu={(e) => { e.preventDefault(); setContextMenu({ x: e.clientX, y: e.clientY, arquivo: cut.arquivo }) }}
                  onToggleTag={handleToggleTag} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Floating player for list view */}
      {playingId && viewMode === 'list' && (
        <div className="fixed bottom-5 right-5 z-50 w-[240px] rounded-[18px] overflow-hidden pop bg-black anim-sheet">
          <video src={videoUrl(playingId)} controls autoPlay onEnded={() => setPlayingId(null)} className="w-full aspect-[9/16] object-cover" />
          <button aria-label="Fechar player" onClick={() => setPlayingId(null)} className="absolute top-2 right-2 w-7 h-7 rounded-full bg-black/55 backdrop-blur-md text-white flex items-center justify-center"><X size={14} /></button>
        </div>
      )}

      {contextMenu && contextCut && (
        <div className="fixed z-[999] glass pop rounded-[12px] p-1.5 w-[200px] anim-sheet" style={{ left: Math.min(contextMenu.x, window.innerWidth - 210), top: Math.min(contextMenu.y, window.innerHeight - 170) }}
          onMouseDown={(e) => e.stopPropagation()}>
          <MenuItem icon={playingId === contextCut.arquivo ? Pause : Play} onClick={() => { handlePlay(contextCut); setContextMenu(null) }}>{playingId === contextCut.arquivo ? 'Parar' : 'Assistir'}</MenuItem>
          <MenuItem icon={Pencil} onClick={() => { onEdit(contextCut); setContextMenu(null) }}>Editar legenda</MenuItem>
          <MenuItem icon={Download} onClick={() => { handleDownload(contextCut); setContextMenu(null) }}>Baixar</MenuItem>
          <div className="h-px bg-line-2 my-1 mx-2" />
          <MenuItem icon={Copy} onClick={() => { navigator.clipboard?.writeText(contextCut.titulo || ''); setContextMenu(null) }}>Copiar título</MenuItem>
        </div>
      )}
    </div>
  )
}
