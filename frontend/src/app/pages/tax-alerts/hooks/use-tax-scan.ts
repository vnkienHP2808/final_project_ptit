import { useCallback, useEffect, useRef, useState } from 'react'
import taxAlertService from '@/shared/services/tax-alert.service'
import type { AiJob, TaxScanResult } from '@/shared/types/tax-alert.type'
import { JOB_ACTIVE_STATUSES, SCAN_POLL_MS, SCAN_TIMEOUT_MESSAGE, SCAN_TIMEOUT_MS } from '../tax-alert.constant'
import { scanErrorMessage, taxAlertErrorMessage } from '../tax-alert.util'

type ScanPhase = 'idle' | 'running' | 'done' | 'failed'

interface ScanState {
  phase: ScanPhase
  job: AiJob<TaxScanResult> | null
  /** Câu báo lỗi khi phase = failed (cả khi quá thời gian theo dõi) */
  error: string | null
}

const IDLE: ScanState = { phase: 'idle', job: null, error: null }

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

/**
 * "Quét ngay": POST /ai/tax/scan rồi hỏi GET /ai/jobs/{id} mỗi SCAN_POLL_MS tới khi job xong hoặc quá SCAN_TIMEOUT_MS.
 * Xong (kể cả partial_failed) thì gọi onFinished để trang tải lại danh sách. Rời trang thì ngừng hỏi.
 */
const useTaxScan = (onFinished: () => void) => {
  const [state, setState] = useState<ScanState>(IDLE)
  const run = useRef(0)
  const finished = useRef(onFinished)
  useEffect(() => {
    finished.current = onFinished
  }, [onFinished])
  useEffect(
    () => () => {
      run.current += 1
    },
    []
  )

  const start = useCallback(async () => {
    const id = ++run.current
    const alive = () => run.current === id
    setState({ phase: 'running', job: null, error: null })
    try {
      const { data: created } = await taxAlertService.scan()
      const deadline = Date.now() + SCAN_TIMEOUT_MS
      for (;;) {
        if (!alive()) return
        const { data: job } = await taxAlertService.getJob(created.job_id)
        if (!alive()) return
        if (!JOB_ACTIVE_STATUSES.includes(job.status)) {
          if (job.status === 'failed') setState({ phase: 'failed', job, error: scanErrorMessage(job) })
          else {
            setState({ phase: 'done', job, error: null })
            finished.current()
          }
          return
        }
        setState({ phase: 'running', job, error: null })
        if (Date.now() >= deadline) {
          setState({ phase: 'failed', job, error: SCAN_TIMEOUT_MESSAGE })
          return
        }
        await wait(SCAN_POLL_MS)
      }
    } catch (error) {
      if (alive()) setState({ phase: 'failed', job: null, error: taxAlertErrorMessage(error) })
    }
  }, [])

  const dismiss = useCallback(() => {
    run.current += 1
    setState(IDLE)
  }, [])

  return { ...state, isRunning: state.phase === 'running', start, dismiss }
}

export default useTaxScan
export type { ScanPhase }
