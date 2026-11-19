import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Alert,
  Button,
  DropdownMenu,
  IconButton,
  SidePanel,
  Skeleton,
  Tabs,
  type DropdownItem
} from '@/shared/design-system'
import type { LegalDocumentDetail, LegalVersionView } from '@/shared/types/legal.type'
import { documentTypeLabel } from '../../legal.util'
import { LegalStatusBadge } from '../legal-status-badge'
import AuditTab from './audit-tab'
import ContentTab from './content-tab'
import InfoTab from './info-tab'
import VersionsTab from './versions-tab'

export type LegalDetailTab = 'info' | 'content' | 'versions' | 'audit'

export interface LegalDetailActions {
  review: (versionId: string) => void
  uploadVersion: () => void
  edit: () => void
  withdraw: () => void
  reinstate: () => void
  restore: (version: LegalVersionView) => void
  removeDraft: () => void
}

interface LegalDetailPanelProps {
  open: boolean
  doc: LegalDocumentDetail | null
  isLoading: boolean
  error: string | null
  ingesting: boolean
  canWrite: boolean
  tab: LegalDetailTab
  focusChunkId: string | null
  /** Đổi khi văn bản thay đổi (sau thao tác), để tab Nhật ký tải lại */
  reloadKey: unknown
  actions: LegalDetailActions
  onTabChange: (tab: LegalDetailTab) => void
  onOpenDocument: (documentId: string) => void
  onRetry: () => void
  onClose: () => void
}

/** Thao tác của người duyệt theo trạng thái văn bản (máy trạng thái ở AI: ingestion/domain/lifecycle) */
function menuItems(doc: LegalDocumentDetail, actions: LegalDetailActions): DropdownItem[] {
  const published = !!doc.active_version_id
  const items: DropdownItem[] = []
  if (published && doc.status !== 'withdrawn' && !doc.pending_version)
    items.push({ key: 'version', label: 'Tải phiên bản mới', icon: 'upload', onSelect: actions.uploadVersion })
  if (doc.status !== 'withdrawn')
    items.push({ key: 'edit', label: 'Sửa thông tin', icon: 'edit', onSelect: actions.edit })
  if (published && doc.status === 'withdrawn')
    items.push({ key: 'reinstate', label: 'Dùng lại', icon: 'undo', onSelect: actions.reinstate })
  if (published && doc.status !== 'withdrawn')
    items.push(
      { type: 'divider', key: 'd1' },
      { key: 'withdraw', label: 'Ngừng dùng', icon: 'stop', danger: true, onSelect: actions.withdraw }
    )
  if (!published)
    items.push(
      { type: 'divider', key: 'd2' },
      { key: 'delete', label: 'Xóa bản nháp', icon: 'delete', danger: true, onSelect: actions.removeDraft }
    )
  return items
}

const LegalDetailPanel = ({
  open,
  doc,
  isLoading,
  error,
  ingesting,
  canWrite,
  tab,
  focusChunkId,
  reloadKey,
  actions,
  onTabChange,
  onOpenDocument,
  onRetry,
  onClose
}: LegalDetailPanelProps) => {
  const [copied, setCopied] = useState(false)
  const navigate = useNavigate()
  const pending = doc?.pending_version
  const items = doc && canWrite ? menuItems(doc, actions) : []

  const copyLink = () => {
    void navigator.clipboard?.writeText(window.location.href).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    })
  }

  return (
    <SidePanel
      open={open}
      overlay
      width={720}
      eyebrow={doc ? `${documentTypeLabel(doc.document_type)} · ${doc.document_number}` : undefined}
      title={doc?.title ?? (error ? 'Không mở được văn bản' : 'Đang tải văn bản…')}
      onClose={onClose}
      actions={
        doc && (
          <span className='flex items-center gap-1'>
            {doc.active_version_id && (
              <Button
                size='sm'
                variant='secondary'
                icon='read'
                onClick={() => navigate(`/legal/read/${doc.document_id}`)}
              >
                Đọc toàn văn
              </Button>
            )}
            <IconButton
              icon={copied ? 'check' : 'link'}
              label={copied ? 'Đã chép liên kết' : 'Chép liên kết'}
              onClick={copyLink}
            />
            {items.length > 0 && (
              <DropdownMenu
                trigger={<IconButton icon='more' label='Thao tác khác' />}
                items={items}
                placement='bottom-end'
              />
            )}
          </span>
        )
      }
    >
      {error ? (
        <Alert
          tone='danger'
          title='Không mở được văn bản'
          actions={
            <Button size='sm' icon='reload' onClick={onRetry}>
              Thử lại
            </Button>
          }
        >
          {error}
        </Alert>
      ) : isLoading || !doc ? (
        <div className='flex flex-col gap-3'>
          <Skeleton height={28} />
          <Skeleton height={160} />
        </div>
      ) : (
        <div className='flex flex-col gap-4'>
          <div className='flex flex-wrap items-center gap-2'>
            <LegalStatusBadge status={doc.effective_status} />
          </div>
          {ingesting && (
            <Alert tone='info' title='Đang nạp văn bản' icon='loading'>
              Hệ thống đang tách Điều, Khoản và tạo chỉ mục tìm kiếm. Trang tự cập nhật khi xong (thường dưới một phút).
            </Alert>
          )}
          {pending?.review_status === 'in_review' && (
            <Alert
              tone='warning'
              title={
                doc.active_version_id ? `Phiên bản ${pending.version_no} đang chờ duyệt` : 'Văn bản đang chờ duyệt'
              }
              actions={
                canWrite && (
                  <Button
                    size='sm'
                    variant='primary'
                    icon='safety-certificate'
                    onClick={() => actions.review(pending.version_id)}
                  >
                    Duyệt bản nháp
                  </Button>
                )
              }
            >
              {doc.active_version_id
                ? 'Trợ lý vẫn dùng phiên bản hiện tại cho tới khi bản mới được công bố.'
                : 'Trợ lý chưa dùng văn bản này cho tới khi được công bố.'}
            </Alert>
          )}
          {doc.status === 'withdrawn' && (
            <Alert tone='neutral' title='Văn bản đã ngừng dùng'>
              Trợ lý không trích dẫn văn bản này nữa.
              {canWrite ? ' Chọn "Dùng lại" trong menu thao tác để bật lại.' : ''}
            </Alert>
          )}
          {doc.status === 'failed' && (
            <Alert tone='danger' title='Nạp văn bản bị lỗi'>
              {doc.error ?? 'Không đọc được file.'} {canWrite ? 'Hãy xóa bản nháp và tải lại file khác.' : ''}
            </Alert>
          )}
          <Tabs
            value={tab}
            onChange={(v) => onTabChange(v as LegalDetailTab)}
            tabs={[
              { value: 'info', label: 'Thông tin', icon: 'info-circle' },
              { value: 'content', label: 'Nội dung', icon: 'read' },
              { value: 'versions', label: 'Phiên bản', icon: 'history', count: doc.versions.length },
              { value: 'audit', label: 'Nhật ký', icon: 'audit' }
            ]}
          />
          {tab === 'info' && <InfoTab doc={doc} onOpenDocument={onOpenDocument} />}
          {tab === 'content' && <ContentTab doc={doc} focusChunkId={focusChunkId} />}
          {tab === 'versions' && (
            <VersionsTab doc={doc} canWrite={canWrite} onReview={actions.review} onRestore={actions.restore} />
          )}
          {tab === 'audit' && <AuditTab documentId={doc.document_id} reloadKey={reloadKey} />}
        </div>
      )}
    </SidePanel>
  )
}

export default LegalDetailPanel
