import React, { useCallback, useEffect, useRef, useState } from 'react'
import { MessageSquare, FileText } from 'lucide-react'
import {
  clearMessages,
  fetchMessages,
  fetchStatus,
  getDocumentPdfUrl,
  sendChatMessage,
  uploadDocument,
} from './services/api'
import { ChatPanel } from './components/ChatPanel'
import { PdfViewerPanel } from './components/PdfViewerPanel'

export default function App() {
  const [status, setStatus] = useState(null)
  const [activeDoc, setActiveDoc] = useState(null)
  const [messages, setMessages] = useState([])
  const [sending, setSending] = useState(false)
  const [chatError, setChatError] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)

  // Evidence navigation state (shared between chat citations and WhatsApp-style PDF bar)
  const [selectedMessageId, setSelectedMessageId] = useState(null)
  const [evidenceList, setEvidenceList] = useState([])
  const [activeEvidenceIndex, setActiveEvidenceIndex] = useState(-1)
  const [evidenceJumpToken, setEvidenceJumpToken] = useState(0)

  // Responsive mobile tab switcher ('chat' | 'pdf')
  const [mobileTab, setMobileTab] = useState('chat')

  const fileInputRef = useRef(null)

  // Poll local backend status (Loading -> Ready -> Error)
  const loadStatus = useCallback(async () => {
    try {
      const data = await fetchStatus()
      setStatus(data)
      if (!activeDoc && data.active_document && data.active_document.status === 'ready') {
        setActiveDoc(data.active_document)
      }
    } catch {
      setStatus((prev) => ({
        ...(prev || {}),
        llm: {
          ...(prev?.llm || {}),
          model_name: 'Qwen3-1.7B',
          status: 'error',
          error: 'Backend server unreachable at http://127.0.0.1:8000',
        },
      }))
    }
  }, [activeDoc])

  useEffect(() => {
    loadStatus()
    const id = setInterval(loadStatus, 4000)
    return () => clearInterval(id)
  }, [loadStatus])

  // Load persisted messages when active document changes
  useEffect(() => {
    if (!activeDoc?.id) {
      setMessages([])
      setEvidenceList([])
      setActiveEvidenceIndex(-1)
      setSelectedMessageId(null)
      return
    }
    fetchMessages(activeDoc.id)
      .then((data) => {
        const msgs = data.messages || []
        setMessages(msgs)
        // Restore evidence from latest assistant response if any
        for (let i = msgs.length - 1; i >= 0; i--) {
          if (msgs[i].role === 'assistant' && msgs[i].response) {
            const ev = msgs[i].response.from_document?.evidence || []
            setSelectedMessageId(msgs[i].id)
            setEvidenceList(ev)
            setActiveEvidenceIndex(ev.length > 0 ? 0 : -1)
            break
          }
        }
      })
      .catch(() => {})
  }, [activeDoc?.id])

  const handleUploadClick = () => {
    setUploadError(null)
    fileInputRef.current?.click()
  }

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setUploadError('Please select a valid PDF file.')
      return
    }
    setUploading(true)
    setUploadError(null)
    try {
      const res = await uploadDocument(file)
      setActiveDoc(res.document)
      setMessages([])
      setEvidenceList([])
      setActiveEvidenceIndex(-1)
      setSelectedMessageId(null)
      setMobileTab('pdf')
      loadStatus()
    } catch (err) {
      setUploadError(err.message || 'Failed to upload and index PDF.')
    } finally {
      setUploading(false)
    }
  }

  const handleSendMessage = async (question) => {
    setSending(true)
    setChatError(null)

    const tempUserId = `tmp_${Date.now()}`
    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: 'user', content: question },
    ])

    try {
      const resp = await sendChatMessage(question, activeDoc?.id || null)
      const assistantMsg = {
        id: resp.message_id,
        role: 'assistant',
        content: resp.from_document.answer,
        response: resp,
      }
      setMessages((prev) => [...prev, assistantMsg])

      const ev = resp.from_document?.evidence || []
      setSelectedMessageId(resp.message_id)
      setEvidenceList(ev)
      setActiveEvidenceIndex(ev.length > 0 ? 0 : -1)
      if (ev.length > 0) {
        setEvidenceJumpToken((t) => t + 1)
      }
    } catch (err) {
      setChatError(err.message || 'Failed to get response from local model.')
    } finally {
      setSending(false)
    }
  }

  const handleClearMessages = async () => {
    if (activeDoc?.id) {
      await clearMessages(activeDoc.id).catch(() => {})
    }
    setMessages([])
    setEvidenceList([])
    setActiveEvidenceIndex(-1)
    setSelectedMessageId(null)
    setChatError(null)
  }

  const handleSelectEvidence = (msgId, evList, index) => {
    setSelectedMessageId(msgId)
    setEvidenceList(evList)
    setActiveEvidenceIndex(index)
    setEvidenceJumpToken((t) => t + 1)
    setMobileTab('pdf')
  }

  const handlePrevEvidence = () => {
    if (evidenceList.length === 0) return
    setActiveEvidenceIndex((prev) =>
      prev <= 0 ? evidenceList.length - 1 : prev - 1
    )
    setEvidenceJumpToken((t) => t + 1)
  }

  const handleNextEvidence = () => {
    if (evidenceList.length === 0) return
    setActiveEvidenceIndex((prev) =>
      prev >= evidenceList.length - 1 ? 0 : prev + 1
    )
    setEvidenceJumpToken((t) => t + 1)
  }

  const pdfUrl = activeDoc?.id ? getDocumentPdfUrl(activeDoc.id) : null
  const evidenceBadge =
    evidenceList.length > 0
      ? `${activeEvidenceIndex + 1}/${evidenceList.length}`
      : '0/0'

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#f5f7fa]">
      {/* Hidden shared file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept="application/pdf,.pdf"
        className="hidden"
        onChange={handleFileChange}
      />

      {/* Mobile tab bar */}
      <div className="flex shrink-0 border-b border-slate-200 bg-white lg:hidden">
        <button
          type="button"
          onClick={() => setMobileTab('chat')}
          className={`flex flex-1 items-center justify-center gap-2 py-2.5 text-[13px] font-medium transition ${
            mobileTab === 'chat'
              ? 'border-b-2 border-navy-700 text-navy-900'
              : 'text-slate-500'
          }`}
        >
          <MessageSquare className="h-4 w-4" />
          Assistant
        </button>
        <button
          type="button"
          onClick={() => setMobileTab('pdf')}
          className={`flex flex-1 items-center justify-center gap-2 py-2.5 text-[13px] font-medium transition ${
            mobileTab === 'pdf'
              ? 'border-b-2 border-navy-700 text-navy-900'
              : 'text-slate-500'
          }`}
        >
          <FileText className="h-4 w-4" />
          PDF Viewer
          <span className="rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
            {evidenceBadge}
          </span>
        </button>
      </div>

      {/* Main Split-Screen Workspace: Left ~25% AI Assistant | Right ~75% PDF Viewer */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        <section
          className={`h-full min-h-0 w-full shrink-0 flex-col border-r border-slate-200 lg:flex lg:w-[25%] lg:min-w-[330px] ${
            mobileTab === 'chat' ? 'flex' : 'hidden'
          }`}
        >
          <ChatPanel
            status={status}
            activeDoc={activeDoc}
            messages={messages}
            sending={sending}
            error={chatError}
            selectedMessageId={selectedMessageId}
            activeEvidenceIndex={activeEvidenceIndex}
            onSendMessage={handleSendMessage}
            onClearMessages={handleClearMessages}
            onSelectEvidence={handleSelectEvidence}
            onTriggerUpload={handleUploadClick}
          />
        </section>

        <section
          className={`h-full min-h-0 w-full flex-col lg:flex lg:flex-1 ${
            mobileTab === 'pdf' ? 'flex' : 'hidden'
          }`}
        >
          <PdfViewerPanel
            activeDoc={activeDoc}
            pdfUrl={pdfUrl}
            uploading={uploading}
            uploadError={uploadError}
            evidenceList={evidenceList}
            activeEvidenceIndex={activeEvidenceIndex}
            evidenceJumpToken={evidenceJumpToken}
            onPrevEvidence={handlePrevEvidence}
            onNextEvidence={handleNextEvidence}
            onUploadClick={handleUploadClick}
          />
        </section>
      </div>
    </div>
  )
}
