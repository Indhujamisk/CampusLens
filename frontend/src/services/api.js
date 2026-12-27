const API_BASE = '/api'

export async function fetchStatus() {
  const res = await fetch(`${API_BASE}/status`)
  if (!res.ok) throw new Error(`Status check failed (${res.status})`)
  return res.json()
}

export async function fetchDocuments() {
  const res = await fetch(`${API_BASE}/documents`)
  if (!res.ok) throw new Error(`Failed to fetch documents (${res.status})`)
  return res.json()
}

export async function uploadDocument(file, chunkSize = 250, chunkOverlap = 40) {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(
    `${API_BASE}/documents/upload?chunk_size=${chunkSize}&chunk_overlap=${chunkOverlap}`,
    {
      method: 'POST',
      body: form,
    }
  )
  if (!res.ok) {
    let detail = `Upload failed (${res.status})`
    try {
      const err = await res.json()
      if (err.detail) detail = err.detail
    } catch {}
    throw new Error(detail)
  }
  return res.json()
}

export async function activateDocument(docId) {
  const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(docId)}/activate`, {
    method: 'POST',
  })
  if (!res.ok) throw new Error(`Failed to switch document (${res.status})`)
  return res.json()
}

export function getDocumentPdfUrl(docId) {
  return `${API_BASE}/documents/${encodeURIComponent(docId)}/pdf`
}

export async function fetchMessages(docId) {
  const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(docId)}/messages`)
  if (!res.ok) throw new Error(`Failed to load conversation (${res.status})`)
  return res.json()
}

export async function clearMessages(docId) {
  const res = await fetch(`${API_BASE}/documents/${encodeURIComponent(docId)}/messages`, {
    method: 'DELETE',
  })
  if (!res.ok) throw new Error(`Failed to clear conversation (${res.status})`)
  return res.json()
}

export async function sendChatMessage(question, documentId) {
  const res = await fetch(`${API_BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, document_id: documentId }),
  })
  if (!res.ok) {
    let detail = `Inference failed (${res.status})`
    try {
      const err = await res.json()
      if (err.detail) detail = err.detail
    } catch {}
    throw new Error(detail)
  }
  return res.json()
}
