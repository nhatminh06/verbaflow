import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { GlossaryPanel } from './GlossaryPanel'
import { glossaryApi } from './api'

vi.mock('./api', () => ({ glossaryApi: {
  list: vi.fn(), read: vi.fn(), create: vi.fn(), update: vi.fn(), remove: vi.fn(),
  addEntry: vi.fn(), updateEntry: vi.fn(), removeEntry: vi.fn(), import: vi.fn(),
} }))

const glossary = { glossary_id: 'g1', name: 'Robotics', domain: 'Automation', enabled: true, revision: 2 }

describe('GlossaryPanel', () => {
  afterEach(cleanup)
  beforeEach(() => {
    vi.mocked(glossaryApi.list).mockResolvedValue([glossary])
    vi.mocked(glossaryApi.read).mockResolvedValue({ ...glossary, entries: [] })
  })

  it('renders selection, empty state, labeled controls and assistance data', async () => {
    render(<GlossaryPanel selectedId="g1" onSelect={vi.fn()}/>)
    expect(await screen.findByText('No matching entries.')).toBeInTheDocument()
    expect(screen.getByLabelText('Active glossary')).toHaveValue('g1')
    expect(screen.getByLabelText('Source term')).toBeRequired()
    expect(screen.getByRole('button', { name: 'Add entry' })).toBeEnabled()
  })

  it('keeps entry values and shows import validation errors', async () => {
    vi.mocked(glossaryApi.import).mockRejectedValue(new Error('duplicate_entry'))
    render(<GlossaryPanel selectedId="g1" onSelect={vi.fn()}/>)
    await screen.findByText('No matching entries.')
    const source = screen.getByLabelText('Source term')
    fireEvent.change(source, { target: { value: 'control loop' } })
    const file = Object.assign(new File(['bad'], 'terms.csv', { type: 'text/csv' }), { text: async () => 'bad' })
    fireEvent.change(screen.getByLabelText('Import CSV/JSON'), { target: { files: [file] } })
    expect(await screen.findByRole('alert')).toHaveTextContent('duplicate_entry')
    expect(source).toHaveValue('control loop')
  })

  it('selects a glossary with the native keyboard-accessible control', async () => {
    const onSelect = vi.fn()
    render(<GlossaryPanel selectedId="" onSelect={onSelect}/>)
    await waitFor(() => expect(glossaryApi.list).toHaveBeenCalled())
    fireEvent.change(screen.getByLabelText('Active glossary'), { target: { value: 'g1' } })
    expect(onSelect).toHaveBeenCalledWith('g1')
  })
})
