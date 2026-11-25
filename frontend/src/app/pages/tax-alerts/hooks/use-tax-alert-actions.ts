import { useState } from 'react'
import { useConfirm, useToast } from '@/shared/design-system'
import taxAlertService from '@/shared/services/tax-alert.service'
import type { TaxAlert, TaxAlertFeedbackRequest, TaxAlertFeedbackResponse } from '@/shared/types/tax-alert.type'
import { rateText } from '@/shared/utils/tax-rate.util'
import { isConflict, productLabel, taxAlertErrorMessage } from '../tax-alert.util'

interface UseTaxAlertActionsOptions {
  /** Sau khi trả lời xong (hoặc cảnh báo không còn mở): tải lại bảng, thẻ đếm, đóng chi tiết */
  onChanged: () => void
}

/** Xác nhận, bỏ qua, chọn mức khác cho một cảnh báo; Java đổi loại thuế của sản phẩm khi được (applied) */
const useTaxAlertActions = ({ onChanged }: UseTaxAlertActionsOptions) => {
  const toast = useToast()
  const confirm = useConfirm()
  const [dismissTarget, setDismissTarget] = useState<TaxAlert | null>(null)
  const [overrideTarget, setOverrideTarget] = useState<TaxAlert | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const announce = (body: TaxAlertFeedbackRequest, result: TaxAlertFeedbackResponse) => {
    if (result.applied) toast.success('Đã đổi loại thuế của sản phẩm')
    else if (result.apply_error)
      toast.warning(
        'Đã ghi nhận nhưng chưa đổi được loại thuế của sản phẩm',
        `${result.apply_error}. Hãy sửa loại thuế của sản phẩm thủ công.`
      )
    else if (body.action === 'dismiss') toast.success('Đã bỏ qua cảnh báo')
    else toast.success('Đã ghi nhận câu trả lời')
  }

  /** true khi xong (đóng hộp thoại); false để giữ hộp thoại cho người dùng sửa */
  const send = async (alert: TaxAlert, body: TaxAlertFeedbackRequest) => {
    setBusyId(alert.id)
    try {
      const { data } = await taxAlertService.feedback(alert.id, body)
      announce(body, data)
      onChanged()
      return true
    } catch (error) {
      toast.danger(taxAlertErrorMessage(error))
      // Người khác đã xử lý: tải lại để bảng đúng trạng thái, hộp thoại không còn ý nghĩa
      if (isConflict(error)) {
        onChanged()
        return true
      }
      return false
    } finally {
      setBusyId(null)
    }
  }

  const handleConfirm = async (alert: TaxAlert) => {
    const suggested = rateText(alert.suggested_rate, alert.suggested_treatment) ?? 'mức đề xuất'
    const ok = await confirm({
      title: `Đổi loại thuế của "${productLabel(alert)}"?`,
      description: `Sản phẩm sẽ chuyển sang ${suggested}. Hóa đơn đã lập không bị ảnh hưởng.`,
      confirmText: 'Xác nhận',
      cancelText: 'Hủy'
    })
    if (ok) await send(alert, { action: 'confirm' })
  }

  const handleDismiss = (reason: string) =>
    dismissTarget ? send(dismissTarget, { action: 'dismiss', reason }) : Promise.resolve(false)

  const handleOverride = (taxCategoryId: number, reason: string) =>
    overrideTarget
      ? send(overrideTarget, {
          action: 'override',
          chosen_tax_category_id: taxCategoryId,
          ...(reason ? { reason } : {})
        })
      : Promise.resolve(false)

  return {
    busyId,
    dismissTarget,
    overrideTarget,
    openDismiss: setDismissTarget,
    openOverride: setOverrideTarget,
    closeDismiss: () => setDismissTarget(null),
    closeOverride: () => setOverrideTarget(null),
    handleConfirm,
    handleDismiss,
    handleOverride
  }
}

export default useTaxAlertActions
