import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import 'react-pdf/dist/Page/TextLayer.css'
import {
  ChevronUp,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  Upload,
  FileText,
  Loader2,
  AlertCircle,
  X,
} from 'lucide-react'

// Bundle PDF.js worker locally with Vite so the app works 100% offline with NO CDN calls
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString()

function normalizeForMatch(str) {
  return (str || '')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .replace(/[^\w\s]/g, '')
    .trim()
}

/**
 * Highlights matching phrases directly inside a react-pdf page's textLayer spans.
 * Returns true if at least one genuine match was highlighted on this page.
 */
function applyTextLayerHighlights(pageContainer, pageEvidences, activeEvId) {
  if (!pageContainer) return { matchedIds: new Set() }
  const textLayer = pageContainer.querySelector('.react-pdf__Page__textContent')
  if (!textLayer) return { matchedIds: new Set() }

  // Clear previous highlights cleanly
  textLayer.querySelectorAll('span.campuslens-hl, span.campuslens-hl-active, span.campuslens-hl-pulse').forEach((el) => {
    el.classList.remove('campuslens-hl', 'campuslens-hl-active', 'campuslens-hl-pulse')
    el.removeAttribute('data-ev-id')
  })

  if (!pageEvidences || pageEvidences.length === 0) {
    return { matchedIds: new Set() }
  }

  const spans = Array.from(textLayer.querySelectorAll('span')).filter(
    (s) => s.textContent && s.textContent.trim().length > 0
  )
  if (spans.length === 0) return { matchedIds: new Set() }

  // Build normalized concatenated string mapped back to span indices
  const spanRanges = []
  let fullNorm = ''
  for (let i = 0; i < spans.length; i++) {
    const raw = spans[i].textContent || ''
    const norm = normalizeForMatch(raw)
    if (!norm) continue
    const start = fullNorm.length
    fullNorm += norm + ' '
    spanRanges.push({ span: spans[i], start, end: fullNorm.length - 1, norm })
  }

  const matchedIds = new Set()
  let activeFirstEl = null

  for (const ev of pageEvidences) {
    const isActive = ev.id === activeEvId
    const candidates = []

    // Primary snippet from backend
    if (ev.highlight_text) candidates.push(ev.highlight_text)
    // Fallback: sentence segments from the passage
    if (ev.passage) {
      const sents = ev.passage
        .split(/(?<=[.!?])\s+|\n+/)
        .map((s) => s.trim())
        .filter((s) => s.length >= 24)
        .sort((a, b) => b.length - a.length)
      candidates.push(...sents.slice(0, 4))
    }

    let matched = false
    for (const cand of candidates) {
      const normCand = normalizeForMatch(cand)
      if (normCand.length < 4) continue

      // Try full phrase match first, then leading 65 chars, then 40 chars
      const probes = [normCand]
      if (normCand.length > 75) probes.push(normCand.slice(0, 75))
      if (normCand.length > 42) probes.push(normCand.slice(0, 42))

      for (const probe of probes) {
        const idx = fullNorm.indexOf(probe)
        if (idx >= 0) {
          const endIdx = idx + probe.length
          for (const sr of spanRanges) {
            if (sr.end >= idx && sr.start <= endIdx) {
              sr.span.classList.add(isActive ? 'campuslens-hl-active' : 'campuslens-hl')
              if (isActive) {
                sr.span.classList.add('campuslens-hl-pulse')
                sr.span.setAttribute('data-ev-id', ev.id)
                if (!activeFirstEl) activeFirstEl = sr.span
              }
            }
          }
          matched = true
          matchedIds.add(ev.id)
          break
        }
      }
      if (matched) break
    }

    // Secondary fallback: match high-specificity window of 3+ consecutive words from snippet
    if (!matched && ev.highlight_text) {
      const words = normalizeForMatch(ev.highlight_text).split(' ').filter((w) => w.length >= 3)
      for (let size = Math.min(6, words.length); size >= 3; size--) {
        for (let i = 0; i <= words.length - size; i++) {
          const gram = words.slice(i, i + size).join(' ')
          const idx = fullNorm.indexOf(gram)
          if (idx >= 0) {
            const endIdx = idx + gram.length
            for (const sr of spanRanges) {
              if (sr.end >= idx && sr.start <= endIdx) {
                sr.span.classList.add(isActive ? 'campuslens-hl-active' : 'campuslens-hl')
                if (isActive) {
                  sr.span.classList.add('campuslens-hl-pulse')
                  sr.span.setAttribute('data-ev-id', ev.id)
                  if (!activeFirstEl) activeFirstEl = sr.span
                }
              }
            }
            matched = true
            matchedIds.add(ev.id)
            break
          }
        }
        if (matched) break
      }
    }
  }

  return { matchedIds, activeFirstEl }
}

export function PdfViewerPanel({
  activeDoc,
  pdfUrl,
  uploading,
  uploadError,
  evidenceList,
  activeEvidenceIndex,
  evidenceJumpToken,
  onPrevEvidence,
  onNextEvidence,
  onUploadClick,
}) {
  const [numPages, setNumPages] = useState(0)
  const [currentPage, setCurrentPage] = useState(1)
  const [pageInput, setPageInput] = useState('1')
  const [scale, setScale] = useState(1.0)
  const [containerWidth, setContainerWidth] = useState(640)
  const [pdfError, setPdfError] = useState(null)
  const [unmatchedActiveEv, setUnmatchedActiveEv] = useState(null)
  const [renderedPages, setRenderedPages] = useState({})
  const [visiblePageSet, setVisiblePageSet] = useState(() => new Set([1, 2, 3, 4]))

  const scrollContainerRef = useRef(null)
  const pageRefs = useRef({})

  // Measure container width so PDF fits cleanly on desktop & mobile
  useEffect(() => {
    const el = scrollContainerRef.current
    if (!el) return
    const ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect?.width || 640
      setContainerWidth(Math.max(280, w - 40))
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // Reset state when document changes
  useEffect(() => {
    setNumPages(0)
    setCurrentPage(1)
    setPageInput('1')
    setPdfError(null)
    setRenderedPages({})
    setUnmatchedActiveEv(null)
    pageRefs.current = {}
  }, [pdfUrl])

  // Group evidence items by page number (supports multiple highlights on the same page!)
  const evidenceByPage = useMemo(() => {
    const map = {}
    for (const ev of evidenceList || []) {
      const p = ev.page_number
      if (!map[p]) map[p] = []
      map[p].push(ev)
    }
    return map
  }, [evidenceList])

  const activeEvidence =
    evidenceList && evidenceList.length > 0 && activeEvidenceIndex >= 0
      ? evidenceList[activeEvidenceIndex]
      : null

  // Apply highlights on every rendered page that has evidence
  const runHighlightsForPage = useCallback(
    (pageNum, shouldScrollActive = false) => {
      const el = pageRefs.current[pageNum]
      if (!el) return
      const pageEvs = evidenceByPage[pageNum] || []
      const activeId = activeEvidence?.id || null
      const { matchedIds, activeFirstEl } = applyTextLayerHighlights(el, pageEvs, activeId)

      if (activeEvidence && activeEvidence.page_number === pageNum) {
        if (matchedIds.has(activeEvidence.id)) {
          setUnmatchedActiveEv(null)
          if (shouldScrollActive && activeFirstEl) {
            activeFirstEl.scrollIntoView({ behavior: 'smooth', block: 'center' })
          }
        } else {
          // Honest fallback — never show a fake highlight!
          setUnmatchedActiveEv(activeEvidence)
        }
      }
    },
    [evidenceByPage, activeEvidence]
  )

  // Re-run highlights whenever evidence selection changes
  useEffect(() => {
    if (!numPages) return
    Object.keys(renderedPages).forEach((pStr) => {
      const p = Number(pStr)
      runHighlightsForPage(p, false)
    })
  }, [evidenceByPage, activeEvidence, numPages, renderedPages, runHighlightsForPage])

  // Track visible page range for smooth performance on large (100-250+ page) PDFs
  useEffect(() => {
    const container = scrollContainerRef.current
    if (!container || !numPages) return
    const observer = new IntersectionObserver(
      (entries) => {
        setVisiblePageSet((prev) => {
          const next = new Set(prev)
          for (const entry of entries) {
            const p = Number(entry.target.getAttribute('data-page-num'))
            if (!p) continue
            if (entry.isIntersecting) {
              for (let k = Math.max(1, p - 2); k <= Math.min(numPages, p + 2); k++) {
                next.add(k)
              }
            }
          }
          return next
        })
      },
      { root: container, rootMargin: '600px 0px' }
    )
    for (let p = 1; p <= numPages; p++) {
      const el = pageRefs.current[p]
      if (el) observer.observe(el)
    }
    return () => observer.disconnect()
  }, [numPages])

  // Jump to active evidence page and scroll directly to highlighted passage
  useEffect(() => {
    if (!activeEvidence || !numPages) {
      setUnmatchedActiveEv(null)
      return
    }
    const targetPage = activeEvidence.page_number
    setCurrentPage(targetPage)
    setPageInput(String(targetPage))
    setVisiblePageSet((prev) => {
      const next = new Set(prev)
      for (let k = Math.max(1, targetPage - 2); k <= Math.min(numPages, targetPage + 2); k++) {
        next.add(k)
      }
      return next
    })

    const pageEl = pageRefs.current[targetPage]
    if (pageEl) {
      // First bring the page into view so PDF.js text layer finishes rendering
      pageEl.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }

    // Attempt highlighting & scrolling to exact span shortly after scroll/render settles
    const timers = [180, 450, 950, 1500].map((delay) =>
      setTimeout(() => {
        runHighlightsForPage(targetPage, true)
      }, delay)
    )
    return () => timers.forEach(clearTimeout)
  }, [activeEvidence, activeEvidenceIndex, evidenceJumpToken, numPages, runHighlightsForPage])

  // Track current visible page on scroll
  const handleScroll = useCallback(() => {
    const container = scrollContainerRef.current
    if (!container || !numPages) return
    const cRect = container.getBoundingClientRect()
    const midY = cRect.top + cRect.height * 0.35

    let closestPage = currentPage
    let closestDist = Infinity
    for (let p = 1; p <= numPages; p++) {
      const el = pageRefs.current[p]
      if (!el) continue
      const r = el.getBoundingClientRect()
      if (r.top <= midY && r.bottom >= midY) {
        closestPage = p
        break
      }
      const dist = Math.abs(r.top - midY)
      if (dist < closestDist) {
        closestDist = dist
        closestPage = p
      }
    }
    if (closestPage !== currentPage) {
      setCurrentPage(closestPage)
      setPageInput(String(closestPage))
    }
  }, [numPages, currentPage])

  const goToPage = (p) => {
    if (!numPages) return
    const clamped = Math.max(1, Math.min(numPages, p))
    setCurrentPage(clamped)
    setPageInput(String(clamped))
    setVisiblePageSet((prev) => {
      const next = new Set(prev)
      for (let k = Math.max(1, clamped - 2); k <= Math.min(numPages, clamped + 2); k++) {
        next.add(k)
      }
      return next
    })
    setTimeout(() => {
      pageRefs.current[clamped]?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }, 30)
  }

  const totalEvidence = evidenceList?.length || 0
  const displayEvidencePos = totalEvidence > 0 ? activeEvidenceIndex + 1 : 0
  const renderedWidth = Math.round(Math.min(containerWidth, 920) * scale)

  return (
    <div className="flex h-full min-h-0 flex-col bg-[#e9edf2]">
      {/* Toolbar */}
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 py-2">
        {/* Left: Page controls */}
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => goToPage(currentPage - 1)}
            disabled={!numPages || currentPage <= 1}
            className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 disabled:opacity-35"
            title="Previous page"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <form
            onSubmit={(e) => {
              e.preventDefault()
              const parsed = parseInt(pageInput, 10)
              if (!isNaN(parsed)) goToPage(parsed)
            }}
            className="flex items-center gap-1 text-[12px] text-slate-600"
          >
            <input
              type="text"
              value={pageInput}
              onChange={(e) => setPageInput(e.target.value)}
              disabled={!numPages}
              className="w-10 rounded border border-slate-300 px-1.5 py-0.5 text-center text-[12px] font-medium text-slate-800 focus:border-navy-600 focus:outline-none disabled:bg-slate-50"
              aria-label="Current page"
            />
            <span className="text-slate-400">/ {numPages || 0}</span>
          </form>
          <button
            type="button"
            onClick={() => goToPage(currentPage + 1)}
            disabled={!numPages || currentPage >= numPages}
            className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 disabled:opacity-35"
            title="Next page"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        {/* Center: WhatsApp-style Evidence Navigation Pill */}
        <div
          className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[12px] shadow-sm ${
            totalEvidence > 0
              ? 'border-amber-300 bg-amber-50 text-amber-900'
              : 'border-slate-200 bg-slate-50 text-slate-500'
          }`}
          title="Navigate between cited evidence passages"
        >
          <span className="px-1 text-[11px] font-medium opacity-75">Evidence</span>
          <span className="min-w-[34px] text-center font-semibold tabular-nums">
            {displayEvidencePos} / {totalEvidence}
          </span>
          <button
            type="button"
            onClick={onPrevEvidence}
            disabled={totalEvidence <= 0}
            className="rounded-full p-1 transition hover:bg-amber-200/70 disabled:opacity-30"
            aria-label="Previous evidence passage"
            title="Previous evidence"
          >
            <ChevronUp className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onNextEvidence}
            disabled={totalEvidence <= 0}
            className="rounded-full p-1 transition hover:bg-amber-200/70 disabled:opacity-30"
            aria-label="Next evidence passage"
            title="Next evidence"
          >
            <ChevronDown className="h-3.5 w-3.5" />
          </button>
        </div>

        {/* Right: Zoom & Upload */}
        <div className="flex items-center gap-1.5">
          <div className="hidden items-center gap-0.5 rounded-lg border border-slate-200 bg-slate-50 p-0.5 sm:flex">
            <button
              type="button"
              onClick={() => setScale((s) => Math.max(0.6, +(s - 0.15).toFixed(2)))}
              className="rounded p-1 text-slate-600 hover:bg-white"
              title="Zoom out"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="min-w-[40px] text-center text-[11px] font-medium text-slate-700">
              {Math.round(scale * 100)}%
            </span>
            <button
              type="button"
              onClick={() => setScale((s) => Math.min(2.0, +(s + 0.15).toFixed(2)))}
              className="rounded p-1 text-slate-600 hover:bg-white"
              title="Zoom in"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
          </div>

          <button
            type="button"
            onClick={onUploadClick}
            disabled={uploading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-navy-200 bg-white px-2.5 py-1.5 text-[12px] font-medium text-navy-800 transition hover:bg-navy-50 disabled:opacity-50"
          >
            {uploading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Upload className="h-3.5 w-3.5" />
            )}
            <span>{activeDoc ? 'Replace PDF' : 'Upload PDF'}</span>
          </button>
        </div>
      </div>

      {/* Indexing / upload error bar */}
      {uploading && (
        <div className="flex shrink-0 items-center gap-2 border-b border-navy-100 bg-navy-50 px-4 py-2 text-[12px] text-navy-800">
          <Loader2 className="h-4 w-4 animate-spin" />
          Extracting text, preserving page metadata &amp; building local hybrid index…
        </div>
      )}
      {uploadError && (
        <div className="flex shrink-0 items-center gap-2 border-b border-rose-200 bg-rose-50 px-4 py-2 text-[12px] text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{uploadError}</span>
        </div>
      )}

      {/* Scrollable PDF canvas */}
      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="custom-scroll relative min-h-0 flex-1 overflow-auto px-4 py-5"
      >
        {!pdfUrl ? (
          <div className="flex h-full items-center justify-center">
            <div className="max-w-sm rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center shadow-sm">
              <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-navy-50 text-navy-700">
                <FileText className="h-6 w-6" />
              </div>
              <h3 className="text-[15px] font-semibold text-navy-900">
                No PDF selected
              </h3>
              <p className="mt-1.5 text-[12.5px] leading-relaxed text-slate-500">
                Upload a university syllabus or curriculum PDF (40+ pages supported)
                to inspect pages and verify every citation.
              </p>
              <button
                type="button"
                onClick={onUploadClick}
                disabled={uploading}
                className="mt-4 inline-flex items-center gap-2 rounded-lg bg-navy-700 px-4 py-2 text-[13px] font-medium text-white shadow-sm transition hover:bg-navy-800"
              >
                <Upload className="h-4 w-4" />
                Upload PDF
              </button>
            </div>
          </div>
        ) : pdfError ? (
          <div className="mx-auto max-w-md rounded-xl border border-rose-200 bg-white p-6 text-center text-sm text-rose-800 shadow-sm">
            Failed to render PDF: {pdfError}
          </div>
        ) : (
          <Document
            file={pdfUrl}
            onLoadSuccess={({ numPages: n }) => {
              setNumPages(n)
              setPdfError(null)
            }}
            onLoadError={(err) => setPdfError(err?.message || 'Unable to load PDF')}
            loading={
              <div className="flex items-center justify-center py-20 text-sm text-slate-600">
                <Loader2 className="mr-2 h-5 w-5 animate-spin text-navy-700" />
                Loading document…
              </div>
            }
            className="flex flex-col items-center gap-4"
          >
            {Array.from({ length: numPages }, (_, i) => {
              const pageNum = i + 1
              const hasEv = Boolean(evidenceByPage[pageNum]?.length)
              const isActivePage = activeEvidence?.page_number === pageNum
              const shouldRender =
                visiblePageSet.has(pageNum) || hasEv || Math.abs(pageNum - currentPage) <= 2
              const estHeight = Math.round(renderedWidth * 1.414)
              return (
                <div
                  key={pageNum}
                  data-page-num={pageNum}
                  ref={(el) => {
                    if (el) pageRefs.current[pageNum] = el
                  }}
                  style={{ width: renderedWidth }}
                  className={`relative rounded-md bg-white shadow-md transition-shadow ${
                    isActivePage
                      ? 'ring-2 ring-amber-400 shadow-lg'
                      : hasEv
                        ? 'ring-1 ring-amber-300/80'
                        : 'ring-1 ring-slate-200'
                  }`}
                >
                  <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/90 px-3 py-1 text-[10.5px] font-medium text-slate-500 rounded-t-md">
                    <span>Page {pageNum}</span>
                    {hasEv && (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                        {evidenceByPage[pageNum].length} cited passage
                        {evidenceByPage[pageNum].length === 1 ? '' : 's'}
                      </span>
                    )}
                  </div>
                  {shouldRender ? (
                    <Page
                      pageNumber={pageNum}
                      width={renderedWidth}
                      renderTextLayer={true}
                      renderAnnotationLayer={false}
                      onRenderTextLayerSuccess={() => {
                        setRenderedPages((prev) =>
                          prev[pageNum] ? prev : { ...prev, [pageNum]: true }
                        )
                        runHighlightsForPage(pageNum, false)
                      }}
                    />
                  ) : (
                    <div
                      style={{ height: estHeight }}
                      className="flex items-center justify-center text-[12px] text-slate-300"
                    >
                      Page {pageNum}
                    </div>
                  )}
                </div>
              )
            })}
          </Document>
        )}
      </div>

      {/* Honest fallback panel when exact text-position highlight could not be matched */}
      {unmatchedActiveEv && (
        <div className="shrink-0 border-t border-amber-300 bg-amber-50 px-4 py-2.5 shadow-inner">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <div className="text-[11px] font-semibold text-amber-900">
                Page {unmatchedActiveEv.page_number} — Extracted supporting passage
                (exact position could not be highlighted on this PDF layout)
              </div>
              <p className="mt-1 line-clamp-3 text-[12px] leading-relaxed text-amber-950/90">
                “{unmatchedActiveEv.passage}”
              </p>
            </div>
            <button
              type="button"
              onClick={() => setUnmatchedActiveEv(null)}
              className="rounded p-1 text-amber-700 hover:bg-amber-200/60"
              aria-label="Dismiss passage preview"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
