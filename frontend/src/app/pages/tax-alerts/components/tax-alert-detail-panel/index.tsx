import { useEffect, useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Alert, Button, DateText, DescriptionList, SidePanel, Skeleton, Tag } from '@/shared/design-system'
import taxAlertService from '@/shared/services/tax-alert.service'
import type { TaxAlert, TaxAlertDetail } from '@/shared/types/tax-alert.type'
import type { TaxCategory } from '@/shared/types/tax-category.type'
import { SOURCE_LABELS } from '../../tax-alert.constant'
import { rateText } from '@/shared/utils/tax-rate.util'
import { basisTitle, productLabel, ruleLabel, taxAlertErrorMessage } from '../../tax-alert.util'
import TaxAlertActions from '../tax-alert-actions'
import { AlertStatusBadge, SeverityBadge } from '../tax-alert-badges'

interface TaxAlertDetailPanelProps {
  /** Dòng đang mở trong bảng; bảng chi tiết tải thêm trích dẫn bằng GET /ai/alerts/{id} */
  alert: TaxAlert | null
  categories: Map<number, TaxCategory>
  busy: boolean
  onConfirm: (alert: TaxAlert) => void
  onDismiss: (alert: TaxAlert) => void
  onOverride: (alert: TaxAlert) => void
  onClose: () => void
}

// Độ tin cậy của AI là số 0–1 (luật cố định 1.0, model 0.8)
const PERCENT = 100

const Section = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className='flex flex-col gap-2' aria-label={title}>
    <h3 className='text-text-strong text-sm font-semibold'>{title}</h3>
    {children}
  </section>
)

/** Chi tiết một cảnh báo: lý do, căn cứ pháp lý, câu trích dẫn, mốc thời gian và nút trả lời */
const TaxAlertDetailPanel = ({
  alert,
  categories,
  busy,
  onConfirm,
  onDismiss,
  onOverride,
  onClose
}: TaxAlertDetailPanelProps) => {
  const navigate = useNavigate()
  const [detail, setDetail] = useState<TaxAlertDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const alertId = alert?.id

  useEffect(() => {
    setDetail(null)
    setError(null)
    if (!alertId) return
    let cancelled = false
    taxAlertService
      .get(alertId)
      .then(({ data }) => !cancelled && setDetail(data))
      .catch((e) => !cancelled && setError(taxAlertErrorMessage(e)))
    return () => {
      cancelled = true
    }
  }, [alertId, reloadKey])

  // Hiện ngay dữ liệu của dòng trong bảng, bản đầy đủ (có citations) thay vào khi tải xong
  const fresh = detail && detail.id === alertId ? detail : null
  const view: TaxAlertDetail | null = fresh ?? alert
  const citations = fresh ? (fresh.citations ?? []) : null
  const nameOf = (id: number | null) => (id === null ? null : (categories.get(id)?.name ?? `Loại thuế #${id}`))

  return (
    <SidePanel
      open={!!alert}
      overlay
      width={640}
      eyebrow={view ? `Cảnh báo thuế · ${view.category || 'Chưa có nhóm hàng'}` : undefined}
      title={view ? productLabel(view) : 'Cảnh báo thuế'}
      onClose={onClose}
      actions={
        view && (
          <Button
            size='sm'
            variant='secondary'
            icon='shopping'
            onClick={() => navigate(`/products/${view.product_id}`)}
          >
            Xem sản phẩm
          </Button>
        )
      }
      footer={
        view?.status === 'open' && (
          <TaxAlertActions
            alert={view}
            busy={busy}
            size='md'
            onConfirm={onConfirm}
            onDismiss={onDismiss}
            onOverride={onOverride}
          />
        )
      }
    >
      {view && (
        <div className='flex flex-col gap-5'>
          <div className='flex flex-wrap items-center gap-2'>
            <SeverityBadge severity={view.severity} />
            <AlertStatusBadge status={view.status} />
            <Tag tone={view.source === 'llm' ? 'ai' : 'neutral'}>{SOURCE_LABELS[view.source] ?? view.source}</Tag>
          </div>

          <DescriptionList
            items={[
              {
                label: 'Mức hiện tại',
                value: (
                  <span className='sb-num'>
                    {rateText(view.current_rate, view.current_treatment) ?? 'Chưa gắn loại thuế'}
                    {view.current_tax_category_id !== null && (
                      <span className='text-text-muted'> ({nameOf(view.current_tax_category_id)})</span>
                    )}
                  </span>
                )
              },
              {
                label: 'Mức đề xuất',
                value: (
                  <span className='sb-num font-semibold'>
                    {rateText(view.suggested_rate, view.suggested_treatment) ?? 'Chưa có đề xuất'}
                    {view.suggested_tax_category_id !== null && (
                      <span className='text-text-muted font-normal'> ({nameOf(view.suggested_tax_category_id)})</span>
                    )}
                  </span>
                )
              },
              ...(view.rule_code ? [{ label: 'Luật phát hiện', value: ruleLabel(view.rule_code) }] : []),
              ...(view.confidence !== null && view.confidence !== undefined
                ? [{ label: 'Độ tin cậy', value: `${Math.round(view.confidence * PERCENT)}%` }]
                : []),
              { label: 'Phát hiện lần đầu', value: <DateText value={view.first_detected_at} mode='datetime' /> },
              { label: 'Phát hiện gần nhất', value: <DateText value={view.last_detected_at} mode='datetime' /> },
              ...(view.resolved_at
                ? [{ label: 'Đã xử lý lúc', value: <DateText value={view.resolved_at} mode='datetime' /> }]
                : [])
            ]}
          />

          {view.reasoning && (
            <Section title='Lý do'>
              <p className='text-text-body text-sm whitespace-pre-line'>{view.reasoning}</p>
            </Section>
          )}

          <Section title='Căn cứ pháp lý'>
            {view.legal_basis.length === 0 ? (
              <p className='text-text-muted text-sm'>Không có căn cứ kèm theo.</p>
            ) : (
              <ul className='flex flex-col gap-2'>
                {view.legal_basis.map((basis, index) => (
                  <li
                    key={basis.chunk_id ?? `${basis.document_number}-${index}`}
                    className='border-border-subtle flex flex-col gap-1 rounded-lg border px-3 py-2'
                  >
                    {basis.document_number ? (
                      <Link
                        className='text-text-link sb-num text-sm font-semibold hover:underline'
                        to={`/legal?number=${encodeURIComponent(basis.document_number)}${
                          basis.chunk_id ? `&chunk=${encodeURIComponent(basis.chunk_id)}` : ''
                        }`}
                      >
                        {basisTitle(basis)}
                      </Link>
                    ) : (
                      <span className='text-text-strong text-sm font-semibold'>{basisTitle(basis)}</span>
                    )}
                    {basis.quote && (
                      <blockquote className='text-text-secondary text-sm italic'>“{basis.quote}”</blockquote>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title='Trích dẫn'>
            {error ? (
              <Alert
                tone='warning'
                actions={
                  <Button size='sm' icon='reload' onClick={() => setReloadKey((k) => k + 1)}>
                    Thử lại
                  </Button>
                }
              >
                {error}
              </Alert>
            ) : citations === null ? (
              <Skeleton height={48} />
            ) : citations.length === 0 ? (
              <p className='text-text-muted text-sm'>Không có câu trích dẫn.</p>
            ) : (
              <ul className='flex flex-col gap-2'>
                {citations.map((citation) => (
                  <li key={citation.chunk_id} className='text-text-secondary border-l-2 pl-3 text-sm italic'>
                    “{citation.quote}”
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      )}
    </SidePanel>
  )
}

export default TaxAlertDetailPanel
