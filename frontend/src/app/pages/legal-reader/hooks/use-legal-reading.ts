import { useCallback, useEffect, useState } from 'react'
import legalService from '@/shared/services/legal.service'
import type { LegalReading } from '@/shared/types/legal.type'
import { legalErrorMessage } from '@/app/pages/legal/legal.util'

/** Toàn văn một phiên bản (mặc định bản đang dùng), kèm vị trí đoạn trích dẫn khi có `chunkId` */
const useLegalReading = (documentId: string | null, versionId: string | null, chunkId: string | null) => {
  const [data, setData] = useState<LegalReading | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (!documentId) return
    let cancelled = false
    setIsLoading(true)
    setError(null)
    legalService
      .reading(documentId, { versionId, chunkId })
      .then(({ data }) => !cancelled && setData(data))
      .catch((e) => {
        if (cancelled) return
        setData(null)
        setError(legalErrorMessage(e))
      })
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [documentId, versionId, chunkId, reloadKey])

  const reload = useCallback(() => setReloadKey((k) => k + 1), [])
  return { data, isLoading, error, reload }
}

/** Nội dung một phụ lục, tải khi mở (phụ lục lớn có thể gần 1 MB chữ) */
const useAppendixText = (documentId: string | null, chunkId: string | null) => {
  const [text, setText] = useState<Record<string, string>>({})
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!documentId || !chunkId || text[chunkId] !== undefined) return
    let cancelled = false
    setIsLoading(true)
    setError(null)
    legalService
      .chunks(documentId, { chunk_id: chunkId, size: 1 })
      .then(({ data }) => !cancelled && setText((t) => ({ ...t, [chunkId]: data.items[0]?.content ?? '' })))
      .catch((e) => !cancelled && setError(legalErrorMessage(e)))
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [documentId, chunkId, text])

  return { text: chunkId ? text[chunkId] : undefined, isLoading, error }
}

export { useAppendixText, useLegalReading }
