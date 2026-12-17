import { useCallback, useEffect, useMemo, useState } from 'react'
import { glossaryApi, type Glossary, type GlossaryDetail, type GlossaryEntry } from './api'

const EMPTY_ENTRY: Omit<GlossaryEntry, 'entry_id' | 'glossary_id'> = {
  source_language: 'en', target_language: 'es', source_term: '', preferred_translation: '',
  alternatives: [], case_sensitive: false, enabled: true,
}

export function GlossaryPanel({ selectedId, onSelect }: { selectedId: string; onSelect: (id: string) => void }) {
  const [glossaries, setGlossaries] = useState<Glossary[]>([])
  const [detail, setDetail] = useState<GlossaryDetail>()
  const [entry, setEntry] = useState(EMPTY_ENTRY)
  const [editingId, setEditingId] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [error, setError] = useState('')
  const refresh = useCallback(async (id = selectedId) => {
    const list = await glossaryApi.list(); setGlossaries(list)
    if (id) setDetail(await glossaryApi.read(id)); else setDetail(undefined)
  }, [selectedId])
  useEffect(() => { void refresh().catch((reason: Error) => setError(reason.message)) }, [refresh])
  const entries = useMemo(() => (detail?.entries ?? []).filter((item) => {
    const query = search.toLocaleLowerCase()
    const found = `${item.source_term} ${item.preferred_translation}`.toLocaleLowerCase().includes(query)
    return found && (filter === 'all' || item.source_language === filter)
  }), [detail, search, filter])
  const submitEntry = async (event: React.FormEvent) => {
    event.preventDefault(); if (!detail) return
    try {
      if (editingId) await glossaryApi.updateEntry(detail.glossary_id, editingId, entry)
      else await glossaryApi.addEntry(detail.glossary_id, entry)
      setEntry(EMPTY_ENTRY); setEditingId(''); setError(''); await refresh(detail.glossary_id)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Entry could not be saved.') }
  }
  const create = async () => {
    const name = window.prompt('Glossary name'); if (!name) return
    const created = await glossaryApi.create(name, 'Automation and Robotics'); onSelect(created.glossary_id)
  }
  const importFile = async (file?: File) => {
    if (!file || !detail) return
    try { await glossaryApi.import(detail.glossary_id, file.name.endsWith('.csv') ? 'csv' : 'json', await file.text()); await refresh(detail.glossary_id); setError('') }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Import failed.') }
  }
  const removeGlossary = async () => {
    if (!detail || !window.confirm(`Delete glossary “${detail.name}”? This cannot be undone.`)) return
    try {
      await glossaryApi.remove(detail.glossary_id); onSelect(''); setDetail(undefined); setError(''); await refresh('')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Glossary could not be deleted.') }
  }
  return <section className="glossary-card" aria-labelledby="glossary-title">
    <div className="card-heading"><div><h2 id="glossary-title">Glossary</h2><p>Keep preferred terms consistent across translations.</p></div><button onClick={() => void create()}>New glossary</button></div>
    {error && <p className="asr-error" role="alert">{error}</p>}
    <div className="glossary-toolbar">
      <label>Active glossary<select value={selectedId} onChange={(event) => onSelect(event.target.value)}><option value="">None</option>{glossaries.map((item) => <option key={item.glossary_id} value={item.glossary_id}>{item.name} · r{item.revision}</option>)}</select></label>
      <label>Search entries<input value={search} onChange={(event) => setSearch(event.target.value)}/></label>
      <label>Source language<select value={filter} onChange={(event) => setFilter(event.target.value)}><option value="all">All</option><option value="en">English</option><option value="es">Spanish</option></select></label>
      <label className="import-button">Import CSV/JSON<input type="file" accept=".csv,.json,text/csv,application/json" onChange={(event) => void importFile(event.target.files?.[0])}/></label>
    </div>
    {detail && <>
      <div className="glossary-summary"><strong>{detail.name}</strong><span>{detail.domain} · revision {detail.revision}</span><button onClick={() => void glossaryApi.update(detail.glossary_id, { enabled: !detail.enabled }).then(() => refresh(detail.glossary_id))}>{detail.enabled ? 'Disable' : 'Enable'}</button><button onClick={() => { const name = window.prompt('New glossary name', detail.name); if (name) void glossaryApi.update(detail.glossary_id, { name }).then(() => refresh(detail.glossary_id)) }}>Rename</button><button onClick={() => void removeGlossary()}>Delete glossary</button></div>
      <form className="entry-form" onSubmit={(event) => void submitEntry(event)}>
        <label>Source<select value={entry.source_language} onChange={(event) => setEntry({ ...entry, source_language: event.target.value as 'en' | 'es', target_language: event.target.value === 'en' ? 'es' : 'en' })}><option value="en">English</option><option value="es">Spanish</option></select></label>
        <label>Source term<input required maxLength={160} value={entry.source_term} onChange={(event) => setEntry({ ...entry, source_term: event.target.value })}/></label>
        <label>Preferred translation<input required maxLength={160} value={entry.preferred_translation} onChange={(event) => setEntry({ ...entry, preferred_translation: event.target.value })}/></label>
        <label>Alternatives<input value={entry.alternatives.join(' | ')} onChange={(event) => setEntry({ ...entry, alternatives: event.target.value.split('|').map((value) => value.trim()).filter(Boolean) })}/></label>
        <button type="submit">{editingId ? 'Save entry' : 'Add entry'}</button>{editingId && <button type="button" onClick={() => { setEditingId(''); setEntry(EMPTY_ENTRY) }}>Cancel</button>}
      </form>
      <div className="entry-list" role="list">{entries.length === 0 ? <p className="empty-transcript">No matching entries.</p> : entries.map((item) => <article key={item.entry_id} role="listitem"><div><strong>{item.source_term}</strong><span>{item.source_language.toUpperCase()} → {item.target_language.toUpperCase()}</span></div><p>{item.preferred_translation}</p><button onClick={() => { setEditingId(item.entry_id); setEntry({ ...item, alternatives: item.alternatives }) }}>Edit</button><button onClick={() => void glossaryApi.removeEntry(detail.glossary_id, item.entry_id).then(() => refresh(detail.glossary_id))}>Delete</button></article>)}</div>
    </>}
  </section>
}
