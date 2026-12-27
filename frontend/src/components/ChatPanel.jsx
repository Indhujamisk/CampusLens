import React, { useEffect, useRef, useState } from 'react'
import {
  FileText,
  Send,
  Trash2,
  ExternalLink,
  AlertTriangle,
  BookOpen,
  SearchX,
  Upload,
  Loader2,
  Clock,
  Cpu,
} from 'lucide-react'
import { CampusLensLogo } from './CampusLensLogo'
import { ModelStatusBadge } from './ModelStatusBadge'

const SUGGESTED_QUESTIONS = [
  'What subjects are included in this curriculum?',
  'What topics are covered in Machine Learning?',
  'Which page mentions neural networks?',
  'What is RAG?',
  'Explain gradient descent in simple terms.',
  'Is reinforcement learning included in the syllabus?',
]

function EvidenceCard({ item, index, isActive, onSelect }) {
  return (
    <button
      type="button"
      onClick={() => onSelect(index)}
      className={`group w-full rounded-lg border p-2.5 text-left transition-all ${
        isActive
          ? 'border-amber-400 bg-amber-50/90 shadow-sm ring-1 ring-amber-300'
          : 'border-slate-200 bg-slate-50/70 hover:border-navy-300 hover:bg-navy-50/40'
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <span
            className={`inline-flex shrink-0 items-center rounded px-1.5 py-0.5 text-[11px] font-semibold ${
              isActive
                ? 'bg-amber-500 text-white'
                : 'bg-navy-700 text-white'
            }`}
          >
            Page {item.page_number}
          </span>
          {item.section_heading && (
            <span className="truncate text-[11px] font-medium text-slate-500">
              {item.section_heading}
            </span>
          )}
        </div>
        <span className="inline-flex shrink-0 items-center gap-1 text-[11px] font-medium text-navy-700 group-hover:underline">
          View in PDF
          <ExternalLink className="h-3 w-3" />
        </span>
      </div>
      <p className="mt-1.5 line-clamp-3 text-[12px] leading-relaxed text-slate-600">
        “{item.highlight_text || item.passage}”
      </p>
    </button>
  )
}

function AssistantMessageCard({
  msg,
  isSelectedMessage,
  activeEvidenceIndex,
  onSelectEvidence,
}) {
  const resp = msg.response
  if (!resp) {
    return (
      <div className="max-w-[92%] rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800 shadow-sm">
        {msg.content}
      </div>
    )
  }

  const docSec = resp.from_document || {}
  const genSec = resp.general_explanation || {}
  const metrics = resp.metrics || {}
  const evidence = docSec.evidence || []
  const hasEvidence = evidence.length > 0

  return (
    <div className="max-w-[96%] space-y-2.5">
      {/* SECTION A: FROM YOUR DOCUMENT */}
      <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-3.5 shadow-sm">
        <div className="mb-2 flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            {docSec.found ? (
              <FileText className="h-3.5 w-3.5 text-navy-700" />
            ) : (
              <SearchX className="h-3.5 w-3.5 text-slate-500" />
            )}
            <span className="text-[11px] font-semibold uppercase tracking-wide text-navy-800">
              From your document
            </span>
          </div>
          <span
            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
              hasEvidence
                ? 'bg-navy-50 text-navy-700'
                : 'bg-slate-100 text-slate-500'
            }`}
          >
            {hasEvidence
              ? `${evidence.length} citation${evidence.length === 1 ? '' : 's'}`
              : '0 / 0'}
          </span>
        </div>

        <p
          className={`whitespace-pre-wrap text-[13.5px] leading-relaxed ${
            docSec.found ? 'text-slate-800' : 'italic text-slate-600'
          }`}
        >
          {docSec.answer}
        </p>

        {docSec.note && (
          <div className="mt-2 flex items-start gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11.5px] text-amber-800">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{docSec.note}</span>
          </div>
        )}

        {hasEvidence && (
          <div className="mt-3 space-y-2 border-t border-slate-100 pt-2.5">
            <div className="text-[11px] font-semibold text-slate-500">
              Evidence ({evidence.length} supporting passage
              {evidence.length === 1 ? '' : 's'})
            </div>
            <div className="space-y-1.5">
              {evidence.map((ev, idx) => (
                <EvidenceCard
                  key={ev.id || idx}
                  item={ev}
                  index={idx}
                  isActive={isSelectedMessage && activeEvidenceIndex === idx}
                  onSelect={(i) => onSelectEvidence(msg.id, evidence, i)}
                />
              ))}
            </div>
          </div>
        )}
      </div>

      {/* SECTION B: GENERAL EXPLANATION (strictly separated) */}
      {genSec.included && genSec.content && (
        <div className="rounded-2xl border border-amber-200/90 bg-amber-50/45 p-3.5 shadow-sm">
          <div className="mb-1.5 flex items-center gap-1.5">
            <BookOpen className="h-3.5 w-3.5 text-amber-700" />
            <span className="text-[11px] font-semibold uppercase tracking-wide text-amber-800">
              General explanation (not from your syllabus)
            </span>
          </div>
          <p className="mb-2 rounded-md border border-amber-200/80 bg-white/80 px-2.5 py-1.5 text-[11px] leading-snug text-amber-900">
            {genSec.label ||
              'General explanation (not from your syllabus) — generated using the local AI model and not independently verified.'}
          </p>
          <p className="whitespace-pre-wrap text-[13.5px] leading-relaxed text-slate-800">
            {genSec.content}
          </p>
        </div>
      )}

      {/* Subtle real measured metrics footer */}
      {metrics.total_time_seconds !== undefined && (
        <div className="flex flex-wrap items-center gap-3 px-1 text-[10.5px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3 w-3" />
            {metrics.total_time_seconds}s
          </span>
          {metrics.peak_memory_mb > 0 && (
            <span className="inline-flex items-center gap-1">
              <Cpu className="h-3 w-3" />
              {Math.round(metrics.peak_memory_mb)} MB RAM
            </span>
          )}
          <span className="opacity-80">Gate: {metrics.gate_decision}</span>
        </div>
      )}
    </div>
  )
}

export function ChatPanel({
  status,
  activeDoc,
  messages,
  sending,
  error,
  selectedMessageId,
  activeEvidenceIndex,
  onSendMessage,
  onClearMessages,
  onSelectEvidence,
  onTriggerUpload,
}) {
  const [input, setInput] = useState('')
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  const handleSubmit = (e) => {
    e.preventDefault()
    const trimmed = input.trim()
    if (!trimmed || sending) return
    setInput('')
    onSendMessage(trimmed)
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSubmit(e)
    }
  }

  const llmStatus = status?.llm?.status
  const canSend = !sending && llmStatus !== 'error'

  return (
    <div className="flex h-full min-h-0 flex-col bg-[#f8fafc]">
      {/* Header */}
      <div className="shrink-0 border-b border-slate-200 bg-white px-4 py-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <CampusLensLogo size={32} />
            <div>
              <h1 className="text-[16px] font-bold leading-tight tracking-tight text-navy-900">
                CampusLens
              </h1>
              <p className="text-[11.5px] text-slate-500">
                Look closer. Understand better.
              </p>
            </div>
          </div>

          {messages.length > 0 && (
            <button
              type="button"
              onClick={onClearMessages}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11.5px] font-medium text-slate-600 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
              title="Clear conversation"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Clear</span>
            </button>
          )}
        </div>

        <div className="mt-2.5">
          <ModelStatusBadge llm={status?.llm} embeddings={status?.embeddings} />
        </div>

        {activeDoc && (
          <div className="mt-2 flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11.5px] text-slate-600 border border-slate-200/70">
            <FileText className="h-3.5 w-3.5 shrink-0 text-navy-700" />
            <span className="truncate font-medium text-slate-800">
              {activeDoc.display_name}
            </span>
            <span className="shrink-0 text-slate-400">
              · {activeDoc.page_count}p · {activeDoc.chunk_count} chunks
            </span>
          </div>
        )}
      </div>

      {/* Scrollable conversation area */}
      <div className="custom-scroll min-h-0 flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="mx-auto max-w-md space-y-5 py-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-[15px] font-semibold text-navy-900">
                Ask anything about your syllabus
              </h2>
              <p className="mt-1.5 text-[13px] leading-relaxed text-slate-600">
                CampusLens searches your uploaded PDF locally and shows the exact
                page and supporting passage for every document-grounded answer.
                General concept explanations are always labelled separately.
              </p>

              {!activeDoc && (
                <button
                  type="button"
                  onClick={onTriggerUpload}
                  className="mt-4 inline-flex items-center gap-2 rounded-lg bg-navy-700 px-3.5 py-2 text-[13px] font-medium text-white shadow-sm transition hover:bg-navy-800"
                >
                  <Upload className="h-4 w-4" />
                  Upload a syllabus PDF
                </button>
              )}
            </div>

            <div>
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                Suggested questions
              </p>
              <div className="grid gap-1.5">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => onSendMessage(q)}
                    disabled={!canSend}
                    className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-left text-[12.5px] text-slate-700 transition hover:border-navy-300 hover:bg-navy-50/40 hover:text-navy-900 disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {messages.map((msg) =>
              msg.role === 'user' ? (
                <div key={msg.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-2xl rounded-tr-sm bg-navy-700 px-3.5 py-2.5 text-[13.5px] leading-relaxed text-white shadow-sm">
                    {msg.content}
                  </div>
                </div>
              ) : (
                <div key={msg.id} className="flex justify-start">
                  <AssistantMessageCard
                    msg={msg}
                    isSelectedMessage={selectedMessageId === msg.id}
                    activeEvidenceIndex={activeEvidenceIndex}
                    onSelectEvidence={onSelectEvidence}
                  />
                </div>
              )
            )}

            {sending && (
              <div className="flex justify-start">
                <div className="inline-flex items-center gap-2 rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3 text-[13px] text-slate-600 shadow-sm">
                  <Loader2 className="h-4 w-4 animate-spin text-navy-700" />
                  Searching document &amp; generating locally…
                </div>
              </div>
            )}

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-[12.5px] text-rose-800">
                {error}
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Input box */}
      <form
        onSubmit={handleSubmit}
        className="shrink-0 border-t border-slate-200 bg-white p-3"
      >
        <div className="flex items-end gap-2 rounded-xl border border-slate-300 bg-white p-1.5 shadow-sm focus-within:border-navy-600 focus-within:ring-2 focus-within:ring-navy-100">
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              activeDoc
                ? 'Ask a question about the syllabus or a concept…'
                : 'Upload a PDF or ask a general concept question…'
            }
            className="max-h-28 min-h-[36px] flex-1 resize-none bg-transparent px-2 py-1.5 text-[13.5px] text-slate-800 placeholder:text-slate-400 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!input.trim() || !canSend}
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-navy-700 text-white transition hover:bg-navy-800 disabled:bg-slate-200 disabled:text-slate-400"
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
        <p className="mt-1.5 text-center text-[10.5px] text-slate-400">
          On-device answers only · Always verify citations inside the PDF viewer
        </p>
      </form>
    </div>
  )
}
