import React from 'react'
import { CheckCircle2, AlertCircle, Loader2, ShieldCheck } from 'lucide-react'

export function ModelStatusBadge({ llm, embeddings }) {
  const status = llm?.status || 'loading'
  const modelName = llm?.model_name || 'Qwen3-1.7B'
  const isReady = status === 'ready'
  const isError = status === 'error'
  const embLoading = embeddings?.status === 'loading'

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <div
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
          isReady
            ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
            : isError
              ? 'border-rose-200 bg-rose-50 text-rose-800'
              : 'border-amber-200 bg-amber-50 text-amber-800'
        }`}
        title={
          isError
            ? llm?.error || 'Local model error'
            : isReady
              ? `${modelName} (${llm?.quantization || 'Q4_K_M'}) running locally on ${llm?.device || 'CPU'}`
              : 'Loading local model...'
        }
      >
        {isReady ? (
          <CheckCircle2 className="h-3 w-3 text-emerald-600" />
        ) : isError ? (
          <AlertCircle className="h-3 w-3 text-rose-600" />
        ) : (
          <Loader2 className="h-3 w-3 animate-spin text-amber-600" />
        )}
        <span>{modelName}</span>
        <span className="opacity-70">
          · {isReady ? 'Ready' : isError ? 'Error' : 'Loading'}
          {embLoading ? ' (indexing model…)' : ''}
        </span>
      </div>

      {isReady && llm?.local_only && (
        <span
          className="inline-flex items-center gap-1 rounded-full border border-navy-200 bg-navy-50 px-2 py-0.5 text-[10px] font-semibold tracking-wide text-navy-700"
          title="Running locally on llama.cpp (127.0.0.1). No cloud LLM API is used."
        >
          <ShieldCheck className="h-3 w-3 text-navy-600" />
          LOCAL INFERENCE — NO CLOUD MODEL API
        </span>
      )}
    </div>
  )
}
