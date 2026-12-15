import { useState, useEffect, useRef, useCallback, lazy, Suspense } from 'react'
import { cx } from './cx'
import ConfigPanel from './components/ConfigPanel'
import ProcessingPanel from './components/ProcessingPanel'
import CutsPanel from './components/CutsPanel'
import CommandPalette from './components/CommandPalette'
import { Mark, IconButton, Segmented, Kbd, Sheet, Spinner } from './ui'
const VideoEditor = lazy(() => import('./components/VideoEditor'))
import {
  Scissors, Film, MonitorPlay, PanelLeft, Search, Sun, Moon,
  Check, AlertCircle, Info, Keyboard,
} from 'lucide-react'

const PIPELINE_STEPS = [
  { key: 'download', label: 'Download' },
  { key: 'transcribe', label: 'Transcrição' },
  { key: 'detect', label: 'Detecção' },
  { key: 'cut', label: 'Cortes' },
  { key: 'render', label: 'Render' },
]

function getPipelineState(step, progress) {
  const steps = PIPELINE_STEPS.map(s => ({ ...s, status: 'pending' }))
  if (!step && !progress) return steps
  if (progress >= 100) return steps.map(s => ({ ...s, status: 'done' }))

  const lower = (step || '').toLowerCase()
  let activeIdx = -1
  if (lower.includes('baixando') || lower.includes('download') || lower.includes('enviando')) activeIdx = 0
  else if (lower.includes('transcri') || lower.includes('whisper') || lower.includes('parakeet')) activeIdx = 1
  else if (lower.includes('detect') || lower.includes('highlight') || lower.includes('ia ')) activeIdx = 2
  else if (lower.includes('cort') || lower.includes('extraindo') || lower.includes('refin')) activeIdx = 3
  else if (lower.includes('render') || lower.includes('legenda') || lower.includes('gerando') || lower.includes('aplicando')) activeIdx = 4
  else if (lower.includes('iniciando')) activeIdx = 0

  if (activeIdx >= 0) {
    for (let i = 0; i < activeIdx; i++) steps[i].status = 'done'
    steps[activeIdx].status = 'active'
  }
  return steps
}

function useNarrow(query = '(max-width: 900px)') {
  const [narrow, setNarrow] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const mq = window.matchMedia(query)
    const on = (e) => setNarrow(e.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [query])
  return narrow
}

function useTheme() {
  const [theme, setTheme] = useState(() => document.documentElement.getAttribute('data-theme') || 'dark')
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'light' ? '#f2f2f5' : '#1c1c1e')
    try { localStorage.setItem('ft-theme', theme) } catch { /* sem storage */ }
  }, [theme])
  const toggle = useCallback(() => setTheme(t => (t === 'dark' ? 'light' : 'dark')), [])
  return [theme, toggle]
}

function Toast({ toast, onRemove }) {
  const [leaving, setLeaving] = useState(false)
  useEffect(() => {
    const t = setTimeout(() => {
      setLeaving(true)
      setTimeout(() => onRemove(toast.id), 220)
    }, toast.duration || 3200)
    return () => clearTimeout(t)
  }, [toast.id, toast.duration, onRemove])

  const icons = { success: Check, error: AlertCircle, info: Info }
  const tone = { success: 'text-success', error: 'text-danger', info: 'text-ink-2' }
  const Icon = icons[toast.type] || Info
  return (
    <div
      role="status"
      className={cx('glass pop flex items-center gap-2.5 pl-3 pr-4 h-10 rounded-full text-[13px] text-ink anim-rise transition-[opacity,transform] duration-200', leaving && 'opacity-0 translate-y-2')}
    >
      <Icon size={16} className={tone[toast.type] || 'text-ink-2'} />
      <span className="max-w-[420px] truncate">{toast.message}</span>
    </div>
  )
}

function StatusChip({ processing, progress, step, wsConnected }) {
  if (processing) {
    const pct = Math.max(0, Math.min(100, Math.round(progress || 0)))
    return (
      <div className="flex items-center gap-2 h-8 pl-1.5 pr-3 rounded-full bg-accent-soft text-accent-text" title={step}>
        <span className="relative w-5 h-5">
          <svg viewBox="0 0 20 20" className="w-5 h-5 -rotate-90" aria-hidden="true">
            <circle cx="10" cy="10" r="8" fill="none" stroke="currentColor" strokeOpacity="0.25" strokeWidth="2.5" />
            <circle cx="10" cy="10" r="8" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"
              strokeDasharray={`${(pct / 100) * 50.27} 50.27`} style={{ transition: 'stroke-dasharray 300ms ease-out' }} />
          </svg>
        </span>
        <span className="text-[12px] font-semibold tnum">{pct}%</span>
        <span className="text-[12px] max-w-[160px] truncate opacity-90 max-xl:hidden">{step || 'Processando'}</span>
      </div>
    )
  }
  return (
    <div className="flex items-center gap-2 h-8 px-3 rounded-full text-[12px] text-ink-2" title={wsConnected ? 'Conectado ao servidor' : 'Sem conexão com o servidor, tentando de novo'}>
      <span className={cx('w-2 h-2 rounded-full', wsConnected ? 'bg-success' : 'bg-danger anim-pulse')} />
      <span className="max-md:sr-only">{wsConnected ? 'Pronto' : 'Reconectando'}</span>
    </div>
  )
}

export default function App() {
  const [config, setConfig] = useState(null)
  const [defaults, setDefaults] = useState(null)
  const [processing, setProcessing] = useState(false)
  const [progress, setProgress] = useState(0)
  const [step, setStep] = useState('')
  const [cuts, setCuts] = useState([])
  const [cutsLoaded, setCutsLoaded] = useState(false)
  const [error, setError] = useState('')
  const [editingCut, setEditingCut] = useState(null)
  const [wsConnected, setWsConnected] = useState(false)
  const narrow = useNarrow()
  const [sidebarVisible, setSidebarVisible] = useState(() => localStorage.getItem('ft-sidebar') !== '0' && !window.matchMedia('(max-width: 900px)').matches)
  const [sidebarWidth, setSidebarWidth] = useState(300)
  const [activeMainTab, setActiveMainTab] = useState(() => (window.location.hash === '#cortes' ? 'cuts' : 'import'))
  const [toasts, setToasts] = useState([])
  const [showShortcuts, setShowShortcuts] = useState(false)
  const [showCommand, setShowCommand] = useState(false)
  const [resizing, setResizing] = useState(false)
  const [theme, toggleTheme] = useTheme()
  const wsRef = useRef(null)
  const reconnectRef = useRef(null)
  const toastsIdRef = useRef(0)
  const prevProcessingRef = useRef(false)

  const addToast = useCallback((message, type = 'info') => {
    const id = ++toastsIdRef.current
    setToasts(prev => [...prev, { id, message, type }])
  }, [])
  const removeToast = useCallback((id) => setToasts(prev => prev.filter(t => t.id !== id)), [])

  useEffect(() => { if (!narrow) localStorage.setItem('ft-sidebar', sidebarVisible ? '1' : '0') }, [sidebarVisible, narrow])

  // Hash routing: #importar, #cortes, #editor/<arquivo> (reload keeps your place)
  const pendingEditorRef = useRef(
    window.location.hash.startsWith('#editor/') ? decodeURIComponent(window.location.hash.slice(8)) : null,
  )
  useEffect(() => {
    function fromHash() {
      const h = decodeURIComponent(window.location.hash.slice(1))
      if (h === 'cortes') setActiveMainTab('cuts')
      else if (h.startsWith('editor/')) pendingEditorRef.current = h.slice(7)
      else setActiveMainTab('import')
    }
    window.addEventListener('hashchange', fromHash)
    return () => window.removeEventListener('hashchange', fromHash)
  }, [])
  useEffect(() => {
    const want = pendingEditorRef.current
    if (!want || cuts.length === 0) return
    const cut = cuts.find(c => c.arquivo === want || c.cut_id === want)
    pendingEditorRef.current = null
    if (cut) { setEditingCut(cut); setActiveMainTab('editor') }
  }, [cuts])
  useEffect(() => {
    const next = activeMainTab === 'cuts' ? '#cortes'
      : activeMainTab === 'editor' && editingCut ? `#editor/${encodeURIComponent(editingCut.arquivo || editingCut.cut_id)}`
      : '#importar'
    if (window.location.hash !== next) history.replaceState(null, '', next)
  }, [activeMainTab, editingCut])

  const fetchConfig = useCallback(async () => {
    try {
      const res = await fetch('/api/config')
      const data = await res.json()
      setConfig(data.config)
      setDefaults(data.defaults)
    } catch { /* API fora do ar: a UI mostra o estado offline */ }
  }, [])

  const fetchExistingCuts = useCallback(async () => {
    try {
      const res = await fetch('/api/cuts')
      const data = await res.json()
      if (data.cuts?.length > 0) {
        setCuts(prev => prev.length > 0 ? prev : data.cuts.map(c => ({ ...c, cut_id: c.cut_id || c.arquivo, _new: false })))
      }
    } catch { /* offline */ }
    setCutsLoaded(true)
  }, [])

  const connectWS = useCallback(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${protocol}://${window.location.host}/ws`)
    ws.onopen = () => setWsConnected(true)
    ws.onmessage = (e) => {
      const data = JSON.parse(e.data)
      if (data.type !== 'progress') return
      setProgress(data.progress)
      setStep(data.step)
      if (data.error) {
        setError(data.error)
        addToast(data.error, 'error')
      }
      if (data.cuts) {
        setCuts(data.cuts.map(c => ({ ...c, _new: true })))
        if (data.progress >= 100 && data.cuts.length > 0) setActiveMainTab('cuts')
      }
      if (data.rerendered) {
        setCuts(prev => {
          const idx = prev.findIndex(c => c.cut_id === data.rerendered.cut_id)
          if (idx < 0) return prev
          const updated = [...prev]
          updated[idx] = { ...updated[idx], ...data.rerendered }
          return updated
        })
        setEditingCut(null)
        setActiveMainTab('cuts')
        addToast('Corte re-renderizado', 'success')
      }
      if (data.progress >= 100) setProcessing(false)
    }
    ws.onclose = () => {
      setWsConnected(false)
      setTimeout(() => reconnectRef.current?.(), 2000)
    }
    wsRef.current = ws
  }, [addToast])
  useEffect(() => { reconnectRef.current = connectWS }, [connectWS])

  useEffect(() => {
    fetchConfig()
    fetchExistingCuts()
    connectWS()
    return () => { if (wsRef.current) { wsRef.current.onclose = null; wsRef.current.close() } }
  }, [fetchConfig, fetchExistingCuts, connectWS])

  useEffect(() => {
    if (!processing) return
    const interval = setInterval(async () => {
      try {
        const res = await fetch('/api/status')
        const data = await res.json()
        if (!data.processing) {
          setProcessing(false)
          setProgress(0)
          setStep('')
        } else {
          setProgress(data.progress)
          setStep(data.step)
        }
      } catch { /* offline */ }
    }, 3000)
    return () => clearInterval(interval)
  }, [processing])

  useEffect(() => {
    if (prevProcessingRef.current && !processing && cuts.length > 0) {
      addToast(`Pronto: ${cuts.length} cortes gerados`, 'success')
    }
    prevProcessingRef.current = processing
  }, [processing, cuts.length, addToast])

  useEffect(() => {
    function handleKeyDown(e) {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') { e.preventDefault(); setShowCommand(v => !v); return }
      if ((e.ctrlKey || e.metaKey) && e.key === '/') { e.preventDefault(); setShowShortcuts(v => !v); return }
      if (e.key === 'Escape') { setShowShortcuts(false); setShowCommand(false); return }
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(e.target.tagName)) return
      if (e.ctrlKey || e.metaKey || e.altKey) return
      if (e.key === '1') setActiveMainTab('import')
      if (e.key === '2') setActiveMainTab('cuts')
      if (e.key === '3' && editingCut) setActiveMainTab('editor')
      if (e.key === 'b' || e.key === 'B') setSidebarVisible(v => !v)
      if (e.key === '?') setShowShortcuts(true)
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [editingCut])

  function handleSidebarResize(e) {
    const startX = e.clientX
    const startW = sidebarWidth
    setResizing(true)
    function onMove(ev) { setSidebarWidth(Math.max(260, Math.min(440, startW + ev.clientX - startX))) }
    function onUp() {
      setResizing(false)
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
  }

  const updateConfig = useCallback(async (newConfig) => {
    const res = await fetch('/api/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(newConfig),
    })
    const data = await res.json()
    setConfig(data.config)
  }, [])

  const startProcess = useCallback(async (url, localPath, tag) => {
    setError('')
    setProcessing(true)
    setProgress(0)
    setStep('Iniciando...')
    setCuts([])
    setEditingCut(null)

    const formData = new FormData()
    if (url) formData.append('url', url)
    if (localPath) formData.append('local_path', localPath)
    if (tag) formData.append('tag', tag)

    try {
      const res = await fetch('/api/process', { method: 'POST', body: formData })
      const data = await res.json()
      if (data.status === 'error') {
        setError(data.message)
        setProcessing(false)
        addToast(data.message, 'error')
      }
      if (data.status === 'already_processing') {
        setError('Já existe um processamento rodando')
        setProcessing(true)
      }
      if (data.config) setConfig(data.config)
    } catch {
      setError('Não consegui falar com o servidor. Confira se a API está rodando (python -m api.main).')
      setProcessing(false)
    }
  }, [addToast])

  const uploadVideo = useCallback(async (file, tag) => {
    setError('')
    setProcessing(true)
    setProgress(0)
    setStep('Enviando vídeo...')
    setCuts([])
    setEditingCut(null)

    const formData = new FormData()
    formData.append('video', file)
    if (tag) formData.append('tag', tag)

    try {
      const res = await fetch('/api/process', { method: 'POST', body: formData })
      const data = await res.json()
      if (data.error) {
        setError(data.error)
        setProcessing(false)
        addToast(data.error, 'error')
      }
    } catch {
      setError('Não consegui enviar o vídeo. Confira se a API está rodando.')
      setProcessing(false)
    }
  }, [addToast])

  const handleRerender = useCallback(async (editConfig) => {
    if (!editingCut?.cut_id) return
    setProcessing(true)
    setProgress(0)
    setStep('Re-renderizando...')
    const res = await fetch(`/api/cut/${encodeURIComponent(editingCut.cut_id)}/rerender`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(editConfig),
    })
    const data = await res.json()
    if (data.error) {
      setError(data.error)
      setProcessing(false)
      addToast(data.error, 'error')
    }
  }, [editingCut, addToast])

  const handleEditCut = useCallback((cut) => {
    setEditingCut(cut)
    setActiveMainTab('editor')
  }, [])

  const handleCancelProcess = useCallback(() => {
    setProcessing(false)
    setProgress(0)
    setStep('')
    addToast('Processamento cancelado', 'info')
  }, [addToast])

  const pipeline = getPipelineState(step, progress)
  const tabs = [
    { value: 'import', label: 'Importar', icon: Film, compact: true },
    { value: 'cuts', label: 'Cortes', icon: Scissors, compact: true, badge: cuts.length > 0 ? cuts.length : null },
    { value: 'editor', label: 'Editor', icon: MonitorPlay, compact: true, disabled: !editingCut, title: editingCut ? 'Editor' : 'Abra um corte para editar' },
  ]
  const showSidebar = sidebarVisible && activeMainTab !== 'editor'

  return (
    <div className={cx('relative h-full bg-window text-ink', resizing && 'select-none cursor-col-resize')}>
      {/* Toolbar (glass; content scrolls beneath) */}
      <header className="glass absolute top-0 inset-x-0 z-50 h-[52px] grid grid-cols-[1fr_auto_1fr] items-center px-3 gap-2 md:gap-3 !shadow-[inset_0_-0.5px_0_var(--c-line-2)]">
        <div className="flex items-center gap-2 min-w-0">
          <IconButton label="Mostrar ou esconder ajustes (B)" onClick={() => setSidebarVisible(v => !v)} active={showSidebar} disabled={activeMainTab === 'editor'}>
            <PanelLeft size={17} />
          </IconButton>
          <div className="flex items-center gap-2 pl-1 select-none">
            <Mark size={20} />
            <span className="font-display font-black text-[18px] tracking-[-0.02em] leading-none max-md:sr-only">Fala Tu</span>
          </div>
        </div>

        <Segmented label="Seções" options={tabs} value={activeMainTab} onChange={setActiveMainTab} />

        <div className="flex items-center justify-end gap-1.5 min-w-0">
          <button
            onClick={() => setShowCommand(true)}
            className="hidden lg:flex items-center gap-2 h-8 pl-3 pr-1.5 w-[200px] rounded-full bg-raised hairline text-[13px] text-ink-3 hover:text-ink-2 transition-colors"
          >
            <Search size={14} />
            <span className="flex-1 text-left">Buscar</span>
            <Kbd>Ctrl K</Kbd>
          </button>
          <IconButton label="Buscar (Ctrl K)" className="lg:hidden" onClick={() => setShowCommand(true)}><Search size={17} /></IconButton>
          <StatusChip processing={processing} progress={progress} step={step} wsConnected={wsConnected} />
          <IconButton label={theme === 'dark' ? 'Usar tema claro' : 'Usar tema escuro'} onClick={toggleTheme}>
            {theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}
          </IconButton>
        </div>
      </header>

      {/* Workspace */}
      <div className="flex h-full">
        {showSidebar && narrow && (
          <div className="fixed inset-0 z-40 anim-fade" style={{ background: 'var(--c-scrim)' }} onClick={() => setSidebarVisible(false)} aria-hidden="true" />
        )}
        {showSidebar && (
          <>
            <aside
              className={cx('shrink-0 h-full overflow-y-auto bg-window pt-[52px] shadow-[inset_-0.5px_0_0_var(--c-line)]', narrow ? 'fixed left-0 top-0 z-[45] pop anim-sheet' : 'relative')}
              style={{ width: narrow ? Math.min(320, window.innerWidth - 48) : sidebarWidth }}
              aria-label="Ajustes padrão"
            >
              <ConfigPanel config={config} defaults={defaults} onUpdate={updateConfig} disabled={processing} />
            </aside>
            {!narrow && <div
              role="separator"
              aria-orientation="vertical"
              aria-label="Redimensionar ajustes"
              className={cx('w-1 -ml-0.5 -mr-0.5 z-10 cursor-col-resize transition-colors', resizing ? 'bg-accent' : 'hover:bg-accent/60')}
              onMouseDown={handleSidebarResize}
            />}
          </>
        )}

        <main className="flex-1 min-w-0 h-full overflow-hidden">
          {activeMainTab === 'import' && (
            <ProcessingPanel
              onStart={startProcess}
              onUpload={uploadVideo}
              processing={processing}
              progress={progress}
              step={step}
              error={error}
              pipeline={pipeline}
              onCancel={handleCancelProcess}
              cuts={cuts}
              onOpenCut={handleEditCut}
              onGoCuts={() => setActiveMainTab('cuts')}
            />
          )}

          {activeMainTab === 'cuts' && (
            <CutsPanel
              cuts={cuts}
              loaded={cutsLoaded}
              onEdit={handleEditCut}
              onGoImport={() => setActiveMainTab('import')}
            />
          )}

          {activeMainTab === 'editor' && editingCut && (
            <Suspense fallback={<div className="flex items-center justify-center h-full gap-2 text-ink-3"><Spinner /> Abrindo editor</div>}>
              <VideoEditor
                key={editingCut.cut_id || editingCut.arquivo}
                cut={editingCut}
                config={config}
                theme={theme}
                onRerender={handleRerender}
                onClose={() => { setEditingCut(null); setActiveMainTab('cuts') }}
                processing={processing}
              />
            </Suspense>
          )}
        </main>
      </div>

      {showShortcuts && (
        <Sheet onClose={() => setShowShortcuts(false)} className="max-w-[520px]" label="Atalhos de teclado">
          <div className="flex items-center gap-2 px-5 pt-5 pb-3">
            <Keyboard size={18} className="text-ink-2" />
            <h2 className="text-[15px] font-semibold flex-1">Atalhos de teclado</h2>
            <Kbd>Esc</Kbd>
          </div>
          <div className="grid grid-cols-2 gap-x-8 px-5 pb-5">
            {[
              ['Importar', '1'], ['Cortes', '2'], ['Editor', '3'], ['Mostrar ajustes', 'B'],
              ['Buscar', 'Ctrl K'], ['Atalhos', 'Ctrl /'], ['Fechar', 'Esc'], ['Reproduzir no editor', 'Espaço'],
            ].map(([label, key]) => (
              <div key={label} className="flex items-center justify-between h-9 shadow-[inset_0_-0.5px_0_var(--c-line)] text-[13px] text-ink-2">
                <span>{label}</span><Kbd>{key}</Kbd>
              </div>
            ))}
          </div>
        </Sheet>
      )}

      {showCommand && (
        <CommandPalette
          cuts={cuts}
          theme={theme}
          hasEditor={!!editingCut}
          onNavigate={(tab) => { setActiveMainTab(tab); setShowCommand(false) }}
          onEditCut={(cut) => { handleEditCut(cut); setShowCommand(false) }}
          onToggleSidebar={() => { setSidebarVisible(v => !v); setShowCommand(false) }}
          onShowShortcuts={() => { setShowShortcuts(true); setShowCommand(false) }}
          onToggleTheme={() => { toggleTheme(); setShowCommand(false) }}
          onReloadConfig={() => { fetchConfig(); setShowCommand(false); addToast('Ajustes recarregados', 'info') }}
          onResetConfig={() => { if (defaults) updateConfig(defaults); setShowCommand(false); addToast('Ajustes padrão restaurados', 'info') }}
          onClose={() => setShowCommand(false)}
        />
      )}

      <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-[999] flex flex-col items-center gap-2 pointer-events-none" aria-live="polite">
        {toasts.map(t => <Toast key={t.id} toast={t} onRemove={removeToast} />)}
      </div>
    </div>
  )
}
