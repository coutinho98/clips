import { useState, useEffect, useRef } from 'react'
import { cx } from '../cx'
import { Segmented, Chip, Button, Select, Spinner } from '../ui'
import { TAGS, fmtTime } from '../tags'
import {
  Link2, Upload, HardDrive, AlertCircle, ArrowRight, Check, ArrowUpRight, Film,
} from 'lucide-react'

function PipelineStrip({ pipeline, progress, step, processing, onCancel }) {
  const pct = Math.max(0, Math.min(100, progress || 0))
  return (
    <section aria-label="Progresso do processamento" className="card rounded-[18px] p-5 anim-rise">
      <div className="flex items-center gap-3 mb-4">
        <div className="flex-1 min-w-0">
          <div className="text-[15px] font-semibold truncate">{processing ? (step || 'Processando') : 'Concluído'}</div>
          <div className="text-[12px] text-ink-3 tnum">{Math.round(pct)}% concluído</div>
        </div>
        {processing && <Button size="sm" variant="ghost" onClick={onCancel}>Cancelar</Button>}
      </div>

      <ol className="grid grid-cols-5 gap-1.5">
        {pipeline.map((s, i) => (
          <li key={s.key} className="flex flex-col gap-2 min-w-0">
            <div className="h-1.5 rounded-full overflow-hidden bg-raised-2">
              <div
                className={cx('h-full rounded-full transition-[width] duration-500 ease-out', s.status === 'active' ? 'bg-accent anim-pulse' : 'bg-accent')}
                style={{ width: s.status === 'done' ? '100%' : s.status === 'active' ? '55%' : '0%' }}
              />
            </div>
            <div className={cx('flex items-center gap-1.5 text-[12px] truncate', s.status === 'pending' ? 'text-ink-3' : 'text-ink')}>
              {s.status === 'done' && <Check size={13} className="text-accent-text shrink-0" />}
              {s.status === 'active' && <Spinner size={13} className="text-accent-text shrink-0" />}
              {s.status === 'pending' && <span className="tnum text-ink-3 shrink-0">{i + 1}</span>}
              <span className="truncate">{s.label}</span>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

function RecentCuts({ cuts, onOpenCut, onGoCuts }) {
  const recent = cuts.slice(0, 6)
  if (recent.length === 0) {
    return (
      <div className="rounded-[18px] p-6 bg-surface hairline flex flex-col items-center justify-center text-center gap-3 min-h-[340px]">
        <div className="flex gap-2 opacity-70" aria-hidden="true">
          {[0, 1, 2].map(i => (
            <div key={i} className="w-12 aspect-[9/16] rounded-[8px] bg-raised hairline flex items-end p-1.5" style={{ transform: `translateY(${i === 1 ? -8 : 0}px)` }}>
              <div className="w-full h-1 rounded-full bg-raised-2" />
            </div>
          ))}
        </div>
        <div className="text-[14px] font-semibold">Seus cortes aparecem aqui</div>
        <p className="text-[13px] text-ink-2 max-w-[240px]">Cada momento bom da live vira um vídeo 9:16 com legenda, pronto pra revisar.</p>
      </div>
    )
  }
  return (
    <section aria-label="Últimos cortes">
      <div className="flex items-baseline justify-between mb-3">
        <h2 className="text-[13px] font-semibold text-ink-2">Últimos cortes</h2>
        <button onClick={onGoCuts} className="inline-flex items-center gap-1 text-[13px] font-medium text-accent-text hover:underline underline-offset-4">
          Ver todos <ArrowUpRight size={14} />
        </button>
      </div>
      <div className="grid grid-cols-3 gap-3">
        {recent.map(c => (
          <button key={c.arquivo} onClick={() => onOpenCut(c)} className="group text-left min-w-0" title={`Editar "${c.titulo}"`}>
            <div className="relative aspect-[9/16] rounded-[12px] overflow-hidden bg-raised shadow-card transition-transform duration-200 ease-out group-hover:-translate-y-0.5">
              <img src={`/api/cuts/${encodeURIComponent(c.arquivo)}/thumb`} alt="" loading="lazy" className="w-full h-full object-cover" />
              {c.duracao && (
                <span className="absolute bottom-1.5 right-1.5 text-[11px] font-semibold tnum text-white bg-black/55 backdrop-blur-sm rounded-full px-1.5 leading-[18px]">{fmtTime(c.duracao)}</span>
              )}
            </div>
            <div className="mt-1.5 text-[12px] leading-snug text-ink-2 group-hover:text-ink line-clamp-2">{c.titulo}</div>
          </button>
        ))}
      </div>
    </section>
  )
}

export default function ProcessingPanel({ onStart, onUpload, processing, progress, step, error, pipeline, onCancel, cuts = [], onOpenCut, onGoCuts }) {
  const [url, setUrl] = useState('')
  const fileRef = useRef(null)
  const [localVideos, setLocalVideos] = useState(null)
  const [selectedVideo, setSelectedVideo] = useState('')
  const [source, setSource] = useState('url')
  const [dragOver, setDragOver] = useState(false)
  const [selectedTag, setSelectedTag] = useState(null)

  useEffect(() => {
    fetch('/api/videos').then(r => r.json()).then(d => setLocalVideos(d.videos || [])).catch(() => setLocalVideos([]))
  }, [])

  function handleSubmitUrl(e) {
    e?.preventDefault()
    const u = url.trim()
    if (!u || processing) return
    onStart(u, null, selectedTag)
  }

  function handleFile(file) {
    if (file && !processing) onUpload(file, selectedTag)
  }

  const showPipeline = processing || progress > 0

  return (
    <div className="h-full overflow-y-auto pt-[52px]">
      <div className="max-w-[1160px] mx-auto px-5 md:px-10 pt-9 md:pt-16 pb-16 grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_380px] gap-x-16 gap-y-12">
        <div className="flex flex-col min-w-0">
          <h1 className="font-display font-black text-[40px] md:text-[56px] leading-[0.98] tracking-[-0.035em] max-w-[11ch] text-balance">
            Cole o link da live.
          </h1>
          <p className="mt-5 text-[15px] leading-relaxed text-ink-2 max-w-[46ch]">
            Clips que falam por si: a IA acha os melhores momentos, corta em 9:16 e legenda. Você só revisa.
          </p>

          <div className="mt-8 md:mt-10 flex flex-col gap-5">
            <Segmented
              label="Origem do vídeo"
              className="self-start"
              value={source}
              onChange={setSource}
              options={[
                { value: 'url', label: 'Link', icon: Link2 },
                { value: 'upload', label: 'Arquivo', icon: Upload },
                { value: 'local', label: 'No servidor', icon: HardDrive },
              ]}
            />

            {source === 'url' && (
              <form onSubmit={handleSubmitUrl} className="relative anim-fade">
                <label htmlFor="live-url" className="sr-only">Link da live</label>
                <input
                  id="live-url"
                  type="text"
                  inputMode="url"
                  spellCheck={false}
                  autoComplete="off"
                  autoFocus
                  placeholder="youtube.com/watch?v=…  ou  twitch.tv/…"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  disabled={processing}
                  className="w-full h-14 pl-6 pr-16 rounded-full bg-surface text-[16px] text-ink placeholder:text-ink-3 outline-none shadow-card hairline transition-shadow duration-150 focus:shadow-[var(--shadow-card),0_0_0_0.5px_var(--c-accent),0_0_0_4px_var(--c-accent-soft)] disabled:opacity-50"
                />
                <button
                  type="submit"
                  aria-label="Processar live"
                  disabled={processing || !url.trim()}
                  className={cx(
                    'absolute right-2 top-2 w-10 h-10 rounded-full flex items-center justify-center transition-[transform,background-color,color] duration-200 ease-out',
                    url.trim() || processing ? 'bg-accent text-accent-ink hover:bg-accent-hover active:scale-95' : 'bg-raised-2 text-ink-3 cursor-not-allowed',
                  )}
                >
                  {processing ? <Spinner size={18} /> : <ArrowRight size={20} strokeWidth={2.25} />}
                </button>
              </form>
            )}

            {source === 'upload' && (
              <div
                role="button"
                tabIndex={0}
                aria-label="Enviar arquivo de vídeo"
                onClick={() => !processing && fileRef.current?.click()}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); fileRef.current?.click() } }}
                onDrop={(e) => { e.preventDefault(); setDragOver(false); handleFile(e.dataTransfer.files?.[0]) }}
                onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
                onDragLeave={() => setDragOver(false)}
                className={cx(
                  'flex items-center gap-4 h-28 px-6 rounded-[22px] cursor-pointer transition-colors duration-150 anim-fade',
                  'border border-dashed',
                  dragOver ? 'border-accent bg-accent-soft' : 'border-line-2 bg-surface hover:bg-raised',
                  processing && 'opacity-50 cursor-not-allowed',
                )}
              >
                <div className="w-12 h-12 rounded-full bg-raised-2 flex items-center justify-center shrink-0"><Upload size={20} className="text-ink-2" /></div>
                <div>
                  <div className="text-[15px] font-semibold">{dragOver ? 'Solte para enviar' : 'Arraste um vídeo ou clique para escolher'}</div>
                  <div className="text-[13px] text-ink-3">MP4, MOV, MKV ou AVI</div>
                </div>
                <input ref={fileRef} type="file" accept="video/*" onChange={(e) => handleFile(e.target.files?.[0])} className="hidden" />
              </div>
            )}

            {source === 'local' && (
              <div className="flex gap-2 anim-fade">
                {localVideos === null ? (
                  <div className="flex-1 h-10 rounded-[10px] skeleton" />
                ) : localVideos.length === 0 ? (
                  <p className="text-[13px] text-ink-2 py-2">Nenhum vídeo na pasta do servidor. Use Link ou Arquivo.</p>
                ) : (
                  <>
                    <Select className="flex-1" aria-label="Vídeo no servidor" value={selectedVideo} onChange={(e) => setSelectedVideo(e.target.value)} disabled={processing}>
                      <option value="">Escolha um vídeo…</option>
                      {localVideos.map(v => <option key={v.arquivo} value={v.caminho}>{v.arquivo} · {v.tamanho_mb} MB</option>)}
                    </Select>
                    <Button variant="primary" onClick={() => onStart(null, selectedVideo, selectedTag)} disabled={processing || !selectedVideo}>Processar</Button>
                  </>
                )}
              </div>
            )}

            <div className="flex flex-col gap-2.5">
              <span className="text-[13px] text-ink-2">Foco da IA <span className="text-ink-3">· opcional</span></span>
              <div className="flex flex-wrap gap-1.5">
                {TAGS.map(t => (
                  <Chip key={t.value} dot={t.color} active={selectedTag === t.value} disabled={processing}
                    onClick={() => setSelectedTag(selectedTag === t.value ? null : t.value)}>
                    {t.value}
                  </Chip>
                ))}
              </div>
            </div>

            {error && (
              <div role="alert" className="flex items-start gap-2.5 px-4 py-3 rounded-[14px] text-[13px] text-ink bg-[color-mix(in_srgb,var(--c-danger)_12%,transparent)] shadow-[0_0_0_0.5px_color-mix(in_srgb,var(--c-danger)_45%,transparent)]">
                <AlertCircle size={16} className="text-danger shrink-0 mt-px" />
                <span>{error}</span>
              </div>
            )}

            {showPipeline && (
              <PipelineStrip pipeline={pipeline} progress={progress} step={step} processing={processing} onCancel={onCancel} />
            )}
          </div>
        </div>

        <aside className="min-w-0 xl:pt-3">
          <RecentCuts cuts={cuts} onOpenCut={onOpenCut} onGoCuts={onGoCuts} />
          {cuts.length > 0 && (
            <p className="mt-4 flex items-center gap-1.5 text-[12px] text-ink-3"><Film size={13} /> {cuts.length} cortes na biblioteca</p>
          )}
        </aside>
      </div>
    </div>
  )
}
