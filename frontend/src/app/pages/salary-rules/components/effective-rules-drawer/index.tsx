import { useEffect, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import { Alert, DatePicker, Field, Icon, SidePanel, StateView, Tag } from '@/shared/design-system'
import salaryRuleService from '@/shared/services/salary-rule.service'
import taxPolicyService from '@/shared/services/tax-policy.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import { formatCurrency } from '@/shared/utils/number.util'
import type { SalaryRule } from '@/shared/types/salary-rule.type'
import type { TaxPolicy } from '@/shared/types/tax-policy.type'
import { SALARY_RULE_TYPES, SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import { formatRuleDate, formatRuleValue } from '../../salary-rule.util'
import SALARY_RULE_TYPE_ICONS from '../salary-rule-type-icon'

interface EffectiveRulesDrawerProps {
  open: boolean
  onClose: () => void
}

const EffectiveRulesDrawer = ({ open, onClose }: EffectiveRulesDrawerProps) => {
  const [date, setDate] = useState<Dayjs>(dayjs())
  // Gõ sai hoặc xóa trống: ô hiện lại ngày đang xem (resetKey) và giữ câu lỗi để người dùng biết vì sao
  const [dateError, setDateError] = useState<string | null>(null)
  const [dateResetKey, setDateResetKey] = useState(0)
  const [rules, setRules] = useState<SalaryRule[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [taxPolicy, setTaxPolicy] = useState<TaxPolicy | null>(null)
  const [isTaxPolicyLoading, setIsTaxPolicyLoading] = useState(false)
  const [taxPolicyError, setTaxPolicyError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    let isCancelled = false

    const fetchEffectiveRules = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await salaryRuleService.getEffective(date.format('YYYY-MM-DD'))
        if (!isCancelled) setRules(response.data.data)
      } catch (error) {
        if (!isCancelled) {
          setRules([])
          setLoadError(getErrorMessage(error))
        }
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    const fetchEffectiveTaxPolicy = async () => {
      setIsTaxPolicyLoading(true)
      setTaxPolicyError(null)
      try {
        const response = await taxPolicyService.getEffective(date.format('YYYY-MM-DD'))
        if (!isCancelled) setTaxPolicy(response.data.data)
      } catch (error) {
        if (!isCancelled) {
          setTaxPolicy(null)
          setTaxPolicyError(getErrorMessage(error))
        }
      } finally {
        if (!isCancelled) setIsTaxPolicyLoading(false)
      }
    }

    void fetchEffectiveRules()
    void fetchEffectiveTaxPolicy()
    return () => {
      isCancelled = true
    }
  }, [open, date])

  return (
    <SidePanel open={open} overlay width={560} title='Quy tắc đang áp dụng' onClose={onClose}>
      <div className='flex flex-col gap-4'>
        <p className='text-text-muted text-sm'>Bản sẽ được dùng để tính lương</p>

        <Field
          label='Chọn ngày tính lương'
          htmlFor='effective-rules-date'
          hint='Hệ thống chọn bản quy tắc mới nhất có hiệu lực tại ngày này.'
          error={dateError ?? undefined}
        >
          {/* Không cho xóa trống: chữ trống hoặc gõ sai thì ô hiện lại ngày đang xem, khớp với danh sách bên dưới */}
          <DatePicker
            id='effective-rules-date'
            value={date}
            resetKey={dateResetKey}
            onChange={(value) => {
              if (value) {
                setDateError(null)
                setDate(value)
                return
              }
              setDateResetKey((key) => key + 1)
            }}
            // Lần reset gọi lại với null: bỏ qua để câu lỗi vừa báo không bị xóa
            onInvalidChange={(message) => {
              if (message) setDateError(message)
            }}
          />
        </Field>

        <Alert tone='info' title={`Có ${rules.length} quy tắc đang hiệu lực`}>
          Các quy tắc dưới đây là snapshot tại ngày đã chọn, không phải toàn bộ lịch sử.
        </Alert>

        <div className='flex flex-col gap-2'>
          <div className='flex items-center justify-between gap-2'>
            <span className='text-text-body text-sm font-semibold'>Biểu thuế TNCN</span>
            <Tag tone='warning'>{taxPolicy ? `${taxPolicy.brackets.length} bậc` : 'Chưa cấu hình'}</Tag>
          </div>

          {isTaxPolicyLoading ? (
            <StateView kind='loading' compact />
          ) : taxPolicyError ? (
            <Alert tone='danger' title='Không tải được biểu thuế TNCN'>
              {taxPolicyError}
            </Alert>
          ) : !taxPolicy ? (
            <div className='border-border-default rounded-control text-text-muted border border-dashed px-3 py-2.5 text-xs'>
              Chưa có biểu thuế hiệu lực trong ngày này. Khi tính lương, hệ thống dùng biểu thuế dự phòng trong cấu
              hình.
            </div>
          ) : (
            <div className='border-border-subtle bg-surface-card rounded-control border px-3 py-2.5'>
              <div className='text-text-strong text-sm font-semibold'>{taxPolicy.name}</div>
              <div className='text-text-muted mt-1 text-xs'>
                Hiệu lực từ {formatRuleDate(taxPolicy.effectiveFrom)}
                {taxPolicy.effectiveTo ? ` đến ${formatRuleDate(taxPolicy.effectiveTo)}` : ' – không giới hạn'}
              </div>
              <div className='mt-3 flex flex-col gap-1.5'>
                {taxPolicy.brackets.map((bracket) => (
                  <div
                    key={bracket.id}
                    className='bg-surface-subtle flex items-center justify-between gap-3 rounded-md px-2.5 py-1.5'
                  >
                    <span className='text-text-body sb-num text-sm'>
                      {formatCurrency(Number(bracket.lowerBound))} –{' '}
                      {bracket.upperBound == null ? 'trở lên' : formatCurrency(Number(bracket.upperBound))}
                    </span>
                    <span className='text-text-strong sb-num shrink-0 text-sm font-semibold'>
                      {(Number(bracket.rate) * 100).toLocaleString('vi-VN', {
                        maximumFractionDigits: 2
                      })}
                      %
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {isLoading ? (
          <StateView kind='loading' compact />
        ) : loadError ? (
          <Alert tone='danger' title='Không tải được quy tắc hiệu lực'>
            {loadError}
          </Alert>
        ) : rules.length === 0 ? (
          <StateView kind='empty' compact title='Chưa có quy tắc nào hiệu lực trong ngày này' />
        ) : (
          <div className='flex flex-col gap-4'>
            {SALARY_RULE_TYPES.map((type) => {
              const group = rules.filter((rule) => rule.ruleType === type)
              if (group.length === 0) return null
              const meta = SALARY_RULE_TYPE_META[type]

              return (
                <section key={type} aria-label={meta.label}>
                  <div className='mb-2 flex items-center justify-between gap-2'>
                    <div className='flex items-center gap-1.5'>
                      <Icon name={SALARY_RULE_TYPE_ICONS[type]} size={14} className='text-text-muted' />
                      <span className='text-text-body text-sm font-semibold'>{meta.label}</span>
                    </div>
                    <Tag tone={meta.tone}>{group.length}</Tag>
                  </div>

                  <div className='flex flex-col gap-2'>
                    {group.map((rule) => (
                      <div
                        key={rule.id}
                        className='border-border-subtle bg-surface-card rounded-control border px-3 py-2.5'
                      >
                        <div className='flex items-start justify-between gap-3'>
                          <div className='text-text-strong min-w-0 text-sm font-medium'>{rule.label}</div>
                          <span className='text-text-strong sb-num shrink-0 text-sm font-semibold whitespace-nowrap'>
                            {formatRuleValue(rule.ruleValue, rule.unit)}
                          </span>
                        </div>
                        <div className='text-text-muted mt-1.5 text-xs'>
                          Hiệu lực từ {formatRuleDate(rule.effectiveFrom)}
                          {rule.effectiveTo ? ` đến ${formatRuleDate(rule.effectiveTo)}` : ' – không giới hạn'}
                        </div>
                      </div>
                    ))}
                  </div>
                </section>
              )
            })}
          </div>
        )}

        <div className='bg-surface-subtle rounded-control text-text-muted px-3 py-2.5 text-xs'>
          Chỉ những mã quy tắc có bản hiệu lực mới được hiển thị. Mã chưa cấu hình sẽ dùng giá trị mặc định của hệ thống
          khi tính lương.
        </div>
      </div>
    </SidePanel>
  )
}

export default EffectiveRulesDrawer
