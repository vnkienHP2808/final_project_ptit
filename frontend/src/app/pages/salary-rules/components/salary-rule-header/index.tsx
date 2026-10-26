import { Button, Flex, Tooltip, Typography } from 'antd'
import { CalculatorOutlined, ProfileOutlined, ReloadOutlined } from '@ant-design/icons'

interface SalaryRuleHeaderProps {
  isLoading: boolean
  onReload: () => void
  onOpenEffectiveRules: () => void
}

const SalaryRuleHeader = ({ isLoading, onReload, onOpenEffectiveRules }: SalaryRuleHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-500 text-2xl text-white shadow-lg shadow-blue-200'
      >
        <CalculatorOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Quy tắc tính lương
        </Typography.Title>
        <Typography.Text className='text-sm text-slate-500'>
          Cấu hình lương tối thiểu, bảo hiểm, thuế và hệ số làm thêm theo từng giai đoạn.
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap>
      <Button icon={<ProfileOutlined />} onClick={onOpenEffectiveRules}>
        Bản đang áp dụng
      </Button>
      <Tooltip title='Tải lại dữ liệu'>
        <Button icon={<ReloadOutlined />} onClick={onReload} loading={isLoading} aria-label='Tải lại dữ liệu' />
      </Tooltip>
    </Flex>
  </div>
)

export default SalaryRuleHeader
