import { useEffect, useState } from 'react'
import { Alert, DatePicker, Drawer, Empty, Flex, Spin, Tag, Typography } from 'antd'
import { CalendarOutlined, CheckCircleOutlined, InfoCircleOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import salaryRuleService from '@/shared/services/salary-rule.service'
import { getErrorMessage } from '@/shared/utils/error.util'
import type { SalaryRule } from '@/shared/types/salary-rule.type'
import { SALARY_RULE_TYPES, SALARY_RULE_TYPE_META } from '../../salary-rule.constant'
import { formatRuleDate, formatRuleValue } from '../../salary-rule.util'
import SALARY_RULE_TYPE_ICONS from '../salary-rule-type-icon'

interface EffectiveRulesDrawerProps {
  open: boolean
  onClose: () => void
}

const EffectiveRulesDrawer = ({ open, onClose }: EffectiveRulesDrawerProps) => {
  const [date, setDate] = useState<Dayjs>(dayjs())
  const [rules, setRules] = useState<SalaryRule[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)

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

    void fetchEffectiveRules()
    return () => {
      isCancelled = true
    }
  }, [open, date])

  return (
    <Drawer
      open={open}
      onClose={onClose}
      width={560}
      title={
        <Flex align='center' gap={10}>
          <Flex align='center' justify='center' className='size-9 rounded-xl bg-emerald-50 text-emerald-600'>
            <CheckCircleOutlined />
          </Flex>
          <div>
            <div className='text-base font-semibold'>Quy tắc đang áp dụng</div>
            <div className='text-xs font-normal text-slate-500'>Bản sẽ được dùng để tính lương</div>
          </div>
        </Flex>
      }
    >
      <Flex vertical gap={16}>
        <div>
          <div className='mb-1.5 text-sm font-medium text-slate-700'>Chọn ngày tính lương</div>
          <DatePicker
            value={date}
            onChange={(value) => value && setDate(value)}
            format='DD/MM/YYYY'
            allowClear={false}
            className='!w-full'
            suffixIcon={<CalendarOutlined />}
          />
          <div className='mt-1.5 text-xs text-slate-400'>
            Hệ thống chọn bản quy tắc mới nhất có hiệu lực tại ngày này.
          </div>
        </div>

        <Alert
          type='info'
          showIcon
          icon={<InfoCircleOutlined />}
          message={`Có ${rules.length} quy tắc đang hiệu lực`}
          description='Các quy tắc dưới đây là snapshot tại ngày đã chọn, không phải toàn bộ lịch sử.'
        />

        {isLoading ? (
          <Flex justify='center' className='py-10'>
            <Spin />
          </Flex>
        ) : loadError ? (
          <Alert type='error' showIcon message='Không tải được quy tắc hiệu lực' description={loadError} />
        ) : rules.length === 0 ? (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description='Chưa có quy tắc nào hiệu lực trong ngày này' />
        ) : (
          <Flex vertical gap={18}>
            {SALARY_RULE_TYPES.map((type) => {
              const group = rules.filter((rule) => rule.ruleType === type)
              if (group.length === 0) return null
              const meta = SALARY_RULE_TYPE_META[type]

              return (
                <div key={type}>
                  <Flex align='center' justify='space-between' gap={8} className='mb-2'>
                    <Flex align='center' gap={6}>
                      <span className='text-slate-500'>{SALARY_RULE_TYPE_ICONS[type]}</span>
                      <Typography.Text strong className='text-sm text-slate-700'>
                        {meta.label}
                      </Typography.Text>
                    </Flex>
                    <Tag color={meta.color} className='!mr-0'>
                      {group.length}
                    </Tag>
                  </Flex>

                  <Flex vertical gap={8}>
                    {group.map((rule) => (
                      <div
                        key={rule.id}
                        className='rounded-xl border border-slate-200/80 bg-white px-3 py-2.5 shadow-sm'
                      >
                        <Flex align='flex-start' justify='space-between' gap={12}>
                          <div className='min-w-0'>
                            <div className='text-sm font-medium text-slate-800'>{rule.label}</div>
                          </div>
                          <span className='shrink-0 text-sm font-semibold whitespace-nowrap text-slate-800'>
                            {formatRuleValue(rule.ruleValue, rule.unit)}
                          </span>
                        </Flex>
                        <div className='mt-1.5 text-xs text-slate-500'>
                          Hiệu lực từ {formatRuleDate(rule.effectiveFrom)}
                          {rule.effectiveTo ? ` đến ${formatRuleDate(rule.effectiveTo)}` : ' – không giới hạn'}
                        </div>
                      </div>
                    ))}
                  </Flex>
                </div>
              )
            })}
          </Flex>
        )}

        <div className='rounded-xl bg-slate-50 px-3 py-2.5 text-xs text-slate-500'>
          Chỉ những mã quy tắc có bản hiệu lực mới được hiển thị. Mã chưa cấu hình sẽ dùng giá trị mặc định của hệ thống
          khi tính lương.
        </div>
      </Flex>
    </Drawer>
  )
}

export default EffectiveRulesDrawer
