import { useCallback, useEffect, useState } from 'react'
import legalService from '@/shared/services/legal.service'
import type { LegalDocumentDetail } from '@/shared/types/legal.type'
import { legalErrorMessage } from '../legal.util'

/** Bản nháp đang nạp (worker chưa xong) thì hỏi lại mỗi 3 s, tối đa 3 phút */
const POLL_MS = 3000
const POLL_LIMIT = 60

const isIngesting = (doc: LegalDocumentDetail | null) =>
  !!doc && (doc.status === 'pending' || doc.pending_version?.review_status === 'ingesting')

/** Chi tiết một văn bản cho bảng bên phải; tự theo dõi tới khi bản nháp nạp xong */
const useLegalDocument = (documentId: string | null) => {
  const [doc, setDoc] = useState<LegalDocumentDetail | null>(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [polls, setPolls] = useState(0)

  useEffect(() => {
    if (!documentId) {
      setDoc(null)
      return
    }
    let cancelled = false
    setIsLoading(true)
    legalService
      .get(documentId)
      .then(({ data }) => {
        if (cancelled) return
        setDoc(data)
        setError(null)
      })
      .catch((e) => {
        if (cancelled) return
        setDoc(null)
        setError(legalErrorMessage(e))
      })
      .finally(() => !cancelled && setIsLoading(false))
    return () => {
      cancelled = true
    }
  }, [documentId, reloadKey])

  // Văn bản khác thì đếm lại số lần hỏi
  useEffect(() => setPolls(0), [documentId])

  const ingesting = isIngesting(doc) && doc?.document_id === documentId
  useEffect(() => {
    if (!ingesting || polls >= POLL_LIMIT) return
    const t = setTimeout(() => {
      setPolls((n) => n + 1)
      setReloadKey((k) => k + 1)
    }, POLL_MS)
    return () => clearTimeout(t)
  }, [ingesting, polls, reloadKey])

  const reload = useCallback(() => {
    setPolls(0)
    setReloadKey((k) => k + 1)
  }, [])

  // Đổi sang văn bản khác: không hiện tạm văn bản cũ
  const current = doc?.document_id === documentId ? doc : null
  return { doc: current, isLoading: isLoading && !current, error, ingesting, reload }
}

export default useLegalDocument
