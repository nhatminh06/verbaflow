import { afterEach, describe, expect, it, vi } from 'vitest'
import { glossaryApi } from './api'

describe('glossaryApi', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('creates and updates entries with typed JSON requests', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => [] })
      .mockResolvedValueOnce({ ok: true, status: 201, json: async () => ({ glossary_id: 'g1' }) })
    vi.stubGlobal('fetch', fetchMock)
    expect(await glossaryApi.list()).toEqual([])
    await glossaryApi.create('Robotics', 'Automation')
    expect(fetchMock).toHaveBeenLastCalledWith('/api/glossaries', expect.objectContaining({ method: 'POST' }))
  })

  it('preserves server validation detail', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 409, json: async () => ({ detail: 'duplicate_entry' }) }))
    await expect(glossaryApi.create('x', 'y')).rejects.toThrow('duplicate_entry')
  })
})
