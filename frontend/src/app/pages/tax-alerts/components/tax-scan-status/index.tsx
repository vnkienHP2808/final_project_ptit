import { Alert, Progress } from '@/shared/design-system'
import type { AiJob, TaxScanResult } from '@/shared/types/tax-alert.type'
import type { ScanPhase } from '../../hooks/use-tax-scan'

interface TaxScanStatusProps {
  phase: ScanPhase
  job: AiJob<TaxScanResult> | null
  error: string | null
  onClose: () => void
}

const JOB_STATUS_TEXT: Record<string, string> = {
  queued: 'Đang chờ đến lượt quét…',
  running: 'Đang đối chiếu thuế suất của từng sản phẩm…'
}

/** Tiến trình và kết quả lượt "Quét ngay" ngay trên bảng */
const TaxScanStatus = ({ phase, job, error, onClose }: TaxScanStatusProps) => {
  if (phase === 'idle') return null

  if (phase === 'running') {
    const progress = job?.progress ?? 0
    return (
      <Alert tone='info' icon='loading' title='Đang quét thuế suất sản phẩm'>
        <div className='mt-2 flex flex-col gap-2'>
          <span>{(job && JOB_STATUS_TEXT[job.status]) || 'Đang gửi yêu cầu quét…'}</span>
          {progress > 0 && <Progress value={progress} />}
        </div>
      </Alert>
    )
  }

  if (phase === 'failed') {
    return (
      <Alert tone='danger' title='Không quét được' onClose={onClose}>
        {error}
      </Alert>
    )
  }

  const result = job?.result_summary ?? {}
  const partial = job?.status === 'partial_failed' || (result.errors?.length ?? 0) > 0
  const facts = [
    result.alerts_created ? `${result.alerts_created} cảnh báo mới` : null,
    result.alerts_updated ? `${result.alerts_updated} cảnh báo cập nhật` : null,
    result.alerts_stale ? `${result.alerts_stale} cảnh báo không còn đúng` : null
  ].filter(Boolean)
  return (
    <Alert tone={partial ? 'warning' : 'success'} title='Đã quét xong' onClose={onClose}>
      <div className='flex flex-col gap-1'>
        {result.summary && <span>{result.summary}</span>}
        {facts.length > 0 && <span className='text-text-secondary text-xs'>{facts.join(' · ')}</span>}
        {partial && <span className='text-xs'>Một số sản phẩm chưa kiểm tra được bằng AI; hãy quét lại sau.</span>}
      </div>
    </Alert>
  )
}

export default TaxScanStatus
