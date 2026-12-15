// Tags de corte: um ponto de cor por categoria (sem emoji).
export const TAGS = [
  { value: 'engraçado', color: '#f5c542' },
  { value: 'drama', color: '#ff6b6b' },
  { value: 'reflexão', color: '#6aa9ff' },
  { value: 'dica', color: '#3ccf91' },
  { value: 'polêmica', color: '#ff9147' },
  { value: 'storytelling', color: '#b28cff' },
  { value: 'emocional', color: '#ff7eb6' },
  { value: 'viral', color: '#3fcfe0' },
]

export const isKnownTag = (value) => TAGS.some(t => t.value === value)

export function tagColor(value) {
  return TAGS.find(t => t.value === value)?.color || 'var(--c-ink-3)'
}

export function fmtTime(s) {
  if (!s || Number.isNaN(s)) return '0:00'
  const m = Math.floor(s / 60)
  const sec = Math.floor(s % 60)
  return `${m}:${String(sec).padStart(2, '0')}`
}

export function prettyFolderName(name) {
  if (!name) return 'Sem pasta'
  return name.replace(/_/g, ' ').replace(/\s-\s?/g, ' — ').replace(/\s+/g, ' ').trim()
}
