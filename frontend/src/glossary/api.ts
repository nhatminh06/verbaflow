export interface Glossary { glossary_id: string; name: string; domain: string; enabled: boolean; revision: number }
export interface GlossaryEntry {
  entry_id: string; glossary_id: string; source_language: 'en' | 'es'; target_language: 'en' | 'es'
  source_term: string; preferred_translation: string; alternatives: string[]
  example_context?: string; disambiguation_note?: string; case_sensitive: boolean; enabled: boolean
}
export interface GlossaryDetail extends Glossary { entries: GlossaryEntry[] }

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { ...init, headers: { 'content-type': 'application/json', ...init?.headers } })
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: string }
    throw new Error(body.detail ?? `Request failed (${response.status})`)
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>
}

export const glossaryApi = {
  list: () => request<Glossary[]>('/api/glossaries'),
  read: (id: string) => request<GlossaryDetail>(`/api/glossaries/${id}`),
  create: (name: string, domain: string) => request<Glossary>('/api/glossaries', { method: 'POST', body: JSON.stringify({ name, domain }) }),
  update: (id: string, value: Partial<Pick<Glossary, 'name' | 'domain' | 'enabled'>>) => request<Glossary>(`/api/glossaries/${id}`, { method: 'PATCH', body: JSON.stringify(value) }),
  remove: (id: string) => request<void>(`/api/glossaries/${id}`, { method: 'DELETE' }),
  addEntry: (id: string, value: Omit<GlossaryEntry, 'entry_id' | 'glossary_id'>) => request<GlossaryEntry>(`/api/glossaries/${id}/entries`, { method: 'POST', body: JSON.stringify(value) }),
  updateEntry: (id: string, entryId: string, value: Omit<GlossaryEntry, 'entry_id' | 'glossary_id'>) => request<GlossaryEntry>(`/api/glossaries/${id}/entries/${entryId}`, { method: 'PUT', body: JSON.stringify(value) }),
  removeEntry: (id: string, entryId: string) => request<void>(`/api/glossaries/${id}/entries/${entryId}`, { method: 'DELETE' }),
  import: (id: string, format: 'csv' | 'json', content: string) => request<GlossaryEntry[]>(`/api/glossaries/${id}/import`, { method: 'POST', body: JSON.stringify({ format, content }) }),
}
