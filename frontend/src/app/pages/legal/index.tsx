import { useCallback, useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Alert, Button, Tabs, useConfirm, useToast } from '@/shared/design-system'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import legalService from '@/shared/services/legal.service'
import type { CorpusSuggestion, LegalDocumentDetail, LegalVersionView } from '@/shared/types/legal.type'
import LegalDetailPanel, { type LegalDetailActions, type LegalDetailTab } from './components/legal-detail-panel'
import LegalEditDialog from './components/legal-edit-dialog'
import LegalFilters from './components/legal-filters'
import LegalHeader from './components/legal-header'
import LegalReasonDialog, { type ReasonRequest } from './components/legal-reason-dialog'
import LegalReviewDialog from './components/legal-review-dialog'
import LegalStats from './components/legal-stats'
import LegalSuggestions from './components/legal-suggestions'
import LegalTable from './components/legal-table'
import LegalUploadDialog from './components/legal-upload-dialog'
import useLegalDocument from './hooks/use-legal-document'
import useLegalList from './hooks/use-legal-list'
import useLegalStats from './hooks/use-legal-stats'
import { canWriteLegal, legalErrorMessage } from './legal.util'

const TABS: LegalDetailTab[] = ['info', 'content', 'versions', 'audit']

/** Hai khu của trang: văn bản trong kho (mọi vai trò) và đề xuất bổ sung (chỉ người duyệt) */
const VIEWS = [
  { value: 'documents', label: 'Văn bản trong kho', icon: 'book' as const },
  { value: 'suggestions', label: 'Đề xuất bổ sung', icon: 'file-search' as const }
]

/**
 * Kho luật: mọi vai trò tra cứu văn bản trợ lý đang dùng; người duyệt (TAX_REVIEWER, OWNER) tải lên, duyệt,
 * công bố, ngừng dùng. Văn bản đang mở nằm trên URL (?doc=&tab=&chunk=) để link trích dẫn từ Trợ lý mở đúng chỗ.
 */
const LegalPage = () => {
  const { user } = useAuthenHook()
  const canWrite = canWriteLegal(user?.roles)
  const toast = useToast()
  const confirm = useConfirm()
  const [params, setParams] = useSearchParams()
  const list = useLegalList()
  const { stats, isLoading: statsLoading } = useLegalStats(list.reloadKey)

  const docId = params.get('doc')
  const tabParam = params.get('tab') as LegalDetailTab | null
  const tab: LegalDetailTab = tabParam && TABS.includes(tabParam) ? tabParam : params.get('chunk') ? 'content' : 'info'
  const chunkId = params.get('chunk')
  const detail = useLegalDocument(docId)

  const [uploadOpen, setUploadOpen] = useState(false)
  const [uploadTarget, setUploadTarget] = useState<LegalDocumentDetail | null>(null)
  const [editing, setEditing] = useState<LegalDocumentDetail | null>(null)
  const [reviewVersion, setReviewVersion] = useState<string | null>(null)
  const [reasonRequest, setReasonRequest] = useState<ReasonRequest | null>(null)
  const [lookupError, setLookupError] = useState<string | null>(null)
  // Tải văn bản lên từ một đề xuất: điền sẵn số hiệu, tên; tải xong thì đánh dấu đề xuất đã nạp
  const [fromSuggestion, setFromSuggestion] = useState<CorpusSuggestion | null>(null)
  const [suggestionsKey, setSuggestionsKey] = useState(0)
  const view = canWrite && params.get('view') === 'suggestions' ? 'suggestions' : 'documents'
  // Cùng một object khi đề xuất không đổi: form tải lên chỉ điền lại lúc mở
  const prefill = useMemo(
    () => fromSuggestion && { document_number: fromSuggestion.document_number, title: fromSuggestion.title },
    [fromSuggestion]
  )

  const setUrl = useCallback(
    (changes: Record<string, string | undefined>) =>
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          for (const [k, v] of Object.entries(changes)) {
            if (v) next.set(k, v)
            else next.delete(k)
          }
          return next
        },
        { replace: false }
      ),
    [setParams]
  )

  const openDocument = (id: string, nextTab?: LegalDetailTab) => setUrl({ doc: id, tab: nextTab, chunk: undefined })
  const closeDocument = () => setUrl({ doc: undefined, tab: undefined, chunk: undefined })

  // Link từ trích dẫn của Trợ lý: ?number=<số hiệu>&chunk=<id> → tìm văn bản theo số hiệu rồi mở đúng đoạn
  const number = params.get('number')
  useEffect(() => {
    if (!number) return
    let cancelled = false
    legalService
      .list({ q: number, size: 10 })
      .then(({ data }) => {
        if (cancelled) return
        // Chỉ mở khi số hiệu khớp đúng: ô tìm còn khớp cả tên văn bản khác có nhắc tới số hiệu này
        const key = (s: string) => s.normalize('NFC').replace(/\s+/g, '').toLowerCase()
        const found = data.items.find((d) => key(d.document_number) === key(number))
        if (found) setUrl({ number: undefined, doc: found.document_id, tab: 'content' })
        else {
          setUrl({ number: undefined, chunk: undefined })
          setLookupError(`Không tìm thấy văn bản ${number} trong kho.`)
        }
      })
      .catch((e) => !cancelled && setLookupError(legalErrorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [number, setUrl])

  const openUpload = (suggestion: CorpusSuggestion | null = null) => {
    setUploadTarget(null)
    setFromSuggestion(suggestion)
    setUploadOpen(true)
  }

  const refresh = () => {
    list.reload()
    detail.reload()
  }

  const withReason = (
    request: Omit<ReasonRequest, 'onConfirm'>,
    run: (reason: string) => Promise<unknown>,
    done: string
  ) =>
    setReasonRequest({
      ...request,
      onConfirm: async (reason) => {
        try {
          await run(reason)
          toast.success(done)
          refresh()
          return true
        } catch (e) {
          toast.danger(legalErrorMessage(e))
          return false
        }
      }
    })

  const doc = detail.doc
  const actions: LegalDetailActions = {
    review: (versionId) => setReviewVersion(versionId),
    uploadVersion: () => {
      setUploadTarget(doc)
      setFromSuggestion(null)
      setUploadOpen(true)
    },
    edit: () => setEditing(doc),
    withdraw: () =>
      doc &&
      withReason(
        {
          title: `Ngừng dùng ${doc.document_number}?`,
          description: 'Trợ lý sẽ không trích dẫn văn bản này nữa. Có thể dùng lại sau.',
          confirmText: 'Ngừng dùng',
          icon: 'stop',
          tone: 'danger'
        },
        (reason) => legalService.withdraw(doc.document_id, reason),
        `Đã ngừng dùng ${doc.document_number}`
      ),
    reinstate: () =>
      doc &&
      withReason(
        {
          title: `Dùng lại ${doc.document_number}?`,
          description: 'Trợ lý được trích dẫn văn bản này trở lại (theo ngày hiệu lực).',
          confirmText: 'Dùng lại',
          icon: 'undo'
        },
        (reason) => legalService.reinstate(doc.document_id, reason),
        `Đã dùng lại ${doc.document_number}`
      ),
    restore: (version: LegalVersionView) =>
      doc &&
      withReason(
        {
          title: `Khôi phục phiên bản ${version.version_no}?`,
          description: 'Phiên bản này thay phiên bản đang dùng ngay, không cần nạp lại.',
          confirmText: 'Khôi phục',
          icon: 'rollback',
          tone: 'warning'
        },
        (reason) => legalService.restore(doc.document_id, version.version_id, reason, doc.active_version_id),
        `Đã khôi phục phiên bản ${version.version_no}`
      ),
    removeDraft: async () => {
      if (!doc) return
      const ok = await confirm({
        title: `Xóa bản nháp ${doc.document_number}?`,
        description: 'Văn bản chưa từng công bố nên xóa hẳn khỏi kho, cùng file đã tải lên. Không khôi phục được.',
        confirmText: 'Xóa',
        cancelText: 'Hủy',
        tone: 'danger'
      })
      if (!ok) return
      try {
        await legalService.remove(doc.document_id)
        toast.success(`Đã xóa bản nháp ${doc.document_number}`)
        closeDocument()
        list.reload()
      } catch (e) {
        toast.danger(legalErrorMessage(e))
      }
    }
  }

  return (
    <div className='flex w-full min-w-0 flex-col gap-5'>
      <LegalHeader canWrite={canWrite} isLoading={list.isLoading} onReload={refresh} onUpload={() => openUpload()} />
      {canWrite && (
        <Tabs
          tabs={VIEWS}
          value={view}
          onChange={(v) => setUrl({ view: v === 'suggestions' ? 'suggestions' : undefined })}
        />
      )}
      {lookupError && (
        <Alert tone='warning' onClose={() => setLookupError(null)}>
          {lookupError}
        </Alert>
      )}
      {view === 'suggestions' ? (
        <LegalSuggestions reloadKey={suggestionsKey} onUpload={(s) => openUpload(s)} />
      ) : (
        <>
          <LegalStats
            stats={stats}
            isLoading={statsLoading}
            selected={list.filters.status}
            highlightQueue={canWrite}
            onSelect={list.setStatus}
          />
          {list.loadError ? (
            <Alert
              tone='danger'
              title='Không tải được kho luật'
              actions={
                <Button size='sm' icon='reload' onClick={list.reload}>
                  Thử lại
                </Button>
              }
            >
              {list.loadError}
            </Alert>
          ) : (
            <LegalTable
              rows={list.items}
              total={list.total}
              page={list.page}
              pageSize={list.pageSize}
              isLoading={list.isLoading}
              hasFilters={list.hasFilters}
              canWrite={canWrite}
              selectedId={docId}
              onOpen={(d) => openDocument(d.document_id)}
              onPageChange={list.handlePageChange}
              onClearFilters={list.resetFilters}
              onUpload={() => openUpload()}
              toolbar={
                <LegalFilters
                  searchInput={list.searchInput}
                  filters={list.filters}
                  hasFilters={list.hasFilters}
                  onSearchChange={list.handleSearchChange}
                  onStatusChange={list.setStatus}
                  onTaxTypeChange={list.setTaxType}
                  onDocumentTypeChange={list.setDocumentType}
                  onReset={list.resetFilters}
                />
              }
            />
          )}
        </>
      )}

      <LegalDetailPanel
        open={!!docId}
        doc={doc}
        isLoading={detail.isLoading}
        error={detail.error}
        ingesting={detail.ingesting}
        canWrite={canWrite}
        tab={tab}
        focusChunkId={chunkId}
        reloadKey={doc?.updated_at}
        actions={actions}
        onTabChange={(t) => setUrl({ tab: t === 'info' ? undefined : t })}
        onOpenDocument={(id) => openDocument(id)}
        onRetry={detail.reload}
        onClose={closeDocument}
      />

      <LegalUploadDialog
        open={uploadOpen}
        target={uploadTarget}
        prefill={prefill}
        onClose={() => setUploadOpen(false)}
        onUploaded={(id) => {
          setUploadOpen(false)
          toast.success('Đã tải lên. Văn bản đang được nạp, sau đó chờ duyệt.')
          if (fromSuggestion) {
            legalService
              .closeSuggestion(fromSuggestion.id, 'ingested', 'Đã tải văn bản lên kho')
              .then(() => setSuggestionsKey((k) => k + 1))
              .catch((e) => toast.danger(legalErrorMessage(e)))
            setFromSuggestion(null)
          }
          list.reload()
          if (id === docId) detail.reload()
          else openDocument(id)
        }}
      />
      <LegalEditDialog
        doc={editing}
        onClose={() => setEditing(null)}
        onSaved={() => {
          setEditing(null)
          toast.success('Đã lưu thông tin văn bản')
          refresh()
        }}
      />
      <LegalReviewDialog
        doc={reviewVersion ? doc : null}
        versionId={reviewVersion}
        onClose={() => setReviewVersion(null)}
        onDone={(message) => {
          setReviewVersion(null)
          toast.success(message)
          refresh()
        }}
      />
      <LegalReasonDialog request={reasonRequest} onClose={() => setReasonRequest(null)} />
    </div>
  )
}

export default LegalPage
