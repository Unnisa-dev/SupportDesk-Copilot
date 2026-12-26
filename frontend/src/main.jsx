import { StrictMode, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, BookOpen, Check, ChevronDown, CircleAlert, Clipboard,
  Clock3, FileText, Headphones, History, LayoutPanelTop, Search, Send, Sparkles, Upload,
} from 'lucide-react'
import './styles.css'

const EXAMPLE = 'Hi, my annual subscription renewed five days ago. I meant to cancel it. Can I get a refund?'
const NAV = [
  { id: 'workspace', name: 'Draft workspace', Icon: LayoutPanelTop },
  { id: 'library', name: 'Knowledge library', Icon: BookOpen },
  { id: 'history', name: 'Review history', Icon: History },
]

async function api(path, options) {
  const response = await fetch('/api' + path, options)
  const data = await response.json()
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Check the input and try again.')
  }
  return data
}

function json(method, data) {
  return { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }
}

function Sources({ sources }) {
  return (
    <section className="card mt-5" aria-labelledby="sources-heading">
      <div className="panel-title">
        <BookOpen size={18} />
        <h2 id="sources-heading">Policy sources</h2>
        <span className="ml-auto text-xs text-slate-500">{sources.length} passages</span>
      </div>
      {sources.length ? (
        <div className="divide-y divide-slate-200">
          {sources.map((source) => (
            <details key={source.id} className="group px-5 py-4">
              <summary className="flex cursor-pointer list-none items-center gap-3">
                <FileText size={17} className="shrink-0 text-teal-700" />
                <span>
                  <span className="block text-sm font-semibold">{source.title}</span>
                  <span className="block text-xs text-slate-600">{source.section}{source.methods?.length ? ' · ' + source.methods.join(' + ') : ''}</span>
                </span>
                <ChevronDown size={17} className="ml-auto shrink-0 text-slate-500 group-open:rotate-180" />
              </summary>
              <p className="mt-3 pl-7 text-sm leading-relaxed text-slate-700">{source.excerpt}</p>
            </details>
          ))}
        </div>
      ) : (
        <p className="p-5 text-sm text-slate-600">Search policies or generate a draft to see relevant excerpts here.</p>
      )}
    </section>
  )
}

function App() {
  const [view, setView] = useState('workspace')
  const [ticket, setTicket] = useState('')
  const [reply, setReply] = useState('')
  const [draft, setDraft] = useState(null)
  const [sources, setSources] = useState([])
  const [documents, setDocuments] = useState([])
  const [history, setHistory] = useState([])
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const fileInput = useRef(null)
  const replacement = useRef(null)

  async function run(label, action) {
    setBusy(label)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (problem) {
      setError(problem.message)
    } finally {
      setBusy('')
    }
  }

  useEffect(() => {
    if (view === 'library') run('library', async () => setDocuments(await api('/documents')))
    if (view === 'history') run('history', async () => setHistory(await api('/drafts')))
  }, [view])

  function loadDraft(record) {
    setDraft(record)
    setTicket(record.ticket)
    setReply(record.reply)
    setSources(record.sources)
  }

  function changeTicket(value) {
    setTicket(value)
    setDraft(null)
    setSources([])
    setReply('')
    setError('')
    setNotice('')
  }

  async function upload(file) {
    if (!file) return
    const id = replacement.current
    const data = new FormData()
    data.append('file', file)
    await run('upload', async () => {
      await api(id ? '/documents/' + id : '/documents', {
        method: id ? 'PUT' : 'POST',
        body: data,
      })
      setDocuments(await api('/documents'))
      setNotice(id ? 'Document replaced and reindexed.' : 'Document uploaded and indexed.')
    })
  }

  function chooseFile(id = null) {
    replacement.current = id
    fileInput.current.value = ''
    fileInput.current.click()
  }

  const current = NAV.find((item) => item.id === view)

  return (
    <div className="min-h-screen md:grid md:grid-cols-[220px_1fr] lg:grid-cols-[244px_1fr]">
      <aside className="bg-[#162630] px-4 py-5 text-white md:sticky md:top-0 md:h-screen md:px-5 md:py-7">
        <div className="mb-6 flex items-center gap-3 px-1 md:mb-12">
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-[#b5e8d4] text-[#183b33]">
            <Headphones size={19} />
          </span>
          <span className="text-base font-bold tracking-tight">SupportDesk <span className="font-normal text-slate-300">Copilot</span></span>
        </div>
        <nav aria-label="Main navigation" className="flex flex-wrap gap-1 md:flex-col">
          {NAV.map(({ id, name, Icon }) => (
            <button
              key={id}
              type="button"
              aria-current={view === id ? 'page' : undefined}
              disabled={Boolean(busy)}
              onClick={() => { setView(id); setError(''); setNotice('') }}
              className={'nav-link ' + (view === id ? 'bg-[#2b4049] text-[#c8efdf]' : 'text-slate-300 hover:bg-[#233640]')}
            >
              <Icon size={17} /> {name}
            </button>
          ))}
        </nav>
      </aside>

      <main className="mx-auto w-full max-w-[1320px] px-4 pb-10 pt-6 sm:px-8 lg:px-10 lg:pt-10">
        <div className="mb-7">
          <h1 className="text-3xl font-bold tracking-tight text-[#15272e] sm:text-4xl">{current.name}</h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-600">
            {view === 'workspace' && 'Find the right policy, draft a reply, and review the evidence before you send it.'}
            {view === 'library' && 'Manage the policies and guides the copilot uses as evidence.'}
            {view === 'history' && 'Open a previous review to see the ticket, reply, and source excerpts.'}
          </p>
        </div>

        {error && <p role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900">{error}</p>}
        {notice && <p role="status" className="mb-4 rounded-xl border border-teal-200 bg-teal-50 p-3 text-sm text-teal-900">{notice}</p>}

        {view === 'workspace' && (
          <div className="grid items-start gap-5 xl:grid-cols-2">
            <div>
              <section className="card" aria-labelledby="ticket-heading">
                <div className="panel-title">
                  <Send size={17} />
                  <h2 id="ticket-heading">Customer ticket</h2>
                  <button className="ml-auto text-xs font-semibold text-teal-800 hover:underline" disabled={Boolean(busy)} onClick={() => changeTicket(EXAMPLE)}>
                    Load example
                  </button>
                </div>
                <div className="p-5">
                  <label className="sr-only" htmlFor="ticket">Customer ticket text</label>
                  <textarea id="ticket" className="text-field min-h-40" value={ticket} onChange={(event) => changeTicket(event.target.value)}
                    placeholder="Paste the customer’s message here…" maxLength={6000} disabled={Boolean(busy)} />
                  <div className="mt-1 text-right text-xs text-slate-500">{ticket.length.toLocaleString()} / 6,000</div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button className="primary-btn" disabled={!ticket.trim() || Boolean(busy)}
                      onClick={() => run('draft', async () => loadDraft(await api('/drafts', json('POST', { ticket }))))}>
                      <Sparkles size={16} /> {busy === 'draft' ? 'Drafting…' : 'Generate draft'}
                    </button>
                    <button className="secondary-btn" disabled={!ticket.trim() || Boolean(busy) || Boolean(draft)}
                      onClick={() => run('search', async () => {
                        const matches = await api('/search', json('POST', { ticket }))
                        setSources(matches)
                        if (!matches.length) setNotice('No matching policy passages were found.')
                      })}>
                      <Search size={16} /> {busy === 'search' ? 'Searching…' : 'Search policies'}
                    </button>
                  </div>
                </div>
              </section>
              <Sources sources={sources} />
            </div>

            <section className="card" aria-labelledby="reply-heading">
              <div className="panel-title">
                <Sparkles size={17} />
                <h2 id="reply-heading">Suggested reply</h2>
                {draft && (
                  <span className="ml-auto rounded-full bg-[#edf2f4] px-2.5 py-1 text-xs font-medium text-slate-700">
                    {{ draft: 'Ready to review', manual_review: 'Manual review', saved: 'Saved' }[draft.status]}
                  </span>
                )}
              </div>
              {draft ? (
                <div className="p-5">
                  {draft.note && (
                    <p className="mb-4 flex items-start gap-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
                      <CircleAlert size={17} className="mt-0.5 shrink-0" /> {draft.note}
                    </p>
                  )}
                  <label className="sr-only" htmlFor="reply">Editable support reply</label>
                  <textarea id="reply" className="text-field min-h-52" value={reply}
                    onChange={(event) => setReply(event.target.value)} maxLength={8000}
                    disabled={Boolean(busy)} placeholder="Write your reply here…" />
                  <div className="mt-4 flex flex-wrap gap-2">
                    <button className="primary-btn" disabled={!reply.trim() || Boolean(busy)}
                      onClick={() => run('save', async () => {
                        loadDraft(await api('/drafts/' + draft.id, json('PATCH', { reply })))
                        setNotice('Reply saved to review history.')
                      })}>
                      <Check size={16} /> {busy === 'save' ? 'Saving…' : 'Save reply'}
                    </button>
                    <button className="secondary-btn" disabled={!reply.trim() || Boolean(busy)}
                      onClick={() => run('copy', async () => {
                        await navigator.clipboard.writeText(reply)
                        setNotice('Reply copied.')
                      })}>
                      <Clipboard size={16} /> Copy reply
                    </button>
                  </div>
                </div>
              ) : (
                <div className="grid min-h-72 place-items-center px-6 py-12 text-center">
                  <div className="max-w-xs">
                    <span className="mx-auto mb-4 grid size-12 place-items-center rounded-2xl bg-[#eaf5ef] text-teal-800"><Sparkles size={21} /></span>
                    <p className="font-semibold">{busy === 'draft' ? 'Looking up policy and drafting…' : 'Your draft will appear here'}</p>
                    <p className="mt-2 text-sm leading-relaxed text-slate-600">Generate a reply from the ticket, then check the cited policy passages before using it.</p>
                  </div>
                </div>
              )}
            </section>
          </div>
        )}

        {view === 'library' && (
          <section className="card">
            <div className="panel-title">
              <BookOpen size={18} />
              <h2>Policy documents</h2>
              <button className="primary-btn ml-auto" disabled={Boolean(busy)} onClick={() => chooseFile()}>
                <Upload size={16} /> {busy === 'upload' ? 'Uploading…' : 'Upload file'}
              </button>
              <input type="file" ref={fileInput} hidden accept=".md,.txt" onChange={(event) => upload(event.target.files[0])} />
            </div>
            <p className="border-b border-slate-200 px-5 py-3 text-sm text-slate-600">Markdown or plain text, up to 250 KB per file.</p>
            {busy === 'library' && <p className="p-5 text-sm">Loading documents…</p>}
            {!documents.length && !busy && <p className="p-5 text-sm text-slate-600">Upload a policy document to start the library.</p>}
            <ul className="divide-y divide-slate-200">
              {documents.map((document) => (
                <li key={document.id} className="flex items-center gap-3 px-5 py-4">
                  <FileText size={18} className="shrink-0 text-teal-700" />
                  <span className="min-w-0 flex-1 break-words text-sm font-semibold">{document.title}</span>
                  <button className="secondary-btn" disabled={Boolean(busy)} onClick={() => chooseFile(document.id)}>
                    Replace<span className="sr-only"> {document.title}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {view === 'history' && (
          <section className="card">
            <div className="panel-title"><Clock3 size={18} /><h2>Recent reviews</h2></div>
            {busy === 'history' && <p className="p-5 text-sm">Loading reviews…</p>}
            {!history.length && !busy && <p className="p-5 text-sm text-slate-600">Generated drafts and manual reviews appear here.</p>}
            <ul className="divide-y divide-slate-200">
              {history.map((item) => (
                <li key={item.id}>
                  <button className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-slate-50" disabled={Boolean(busy)}
                    onClick={() => run('open', async () => {
                      loadDraft(await api('/drafts/' + item.id))
                      setView('workspace')
                    })}>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold">{item.ticket}</span>
                      <span className="mt-1 block text-xs text-slate-600">
                        {{ draft: 'Draft', manual_review: 'Manual review', saved: 'Saved reply' }[item.status]} · {item.created_at.slice(0, 10)}
                      </span>
                    </span>
                    <ArrowRight size={17} className="shrink-0 text-teal-800" />
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </main>
    </div>
  )
}

createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>)
