import { Button, IconButton, PageHeader } from '@/shared/design-system'

interface SalaryRuleHeaderProps {
  isLoading: boolean
  onReload: () => void
  onOpenEffectiveRules: () => void
}

const SalaryRuleHeader = ({ isLoading, onReload, onOpenEffectiveRules }: SalaryRuleHeaderProps) => (
  <PageHeader
    title='Quy tắc tính lương'
    description='Cấu hình lương tối thiểu, bảo hiểm, thuế và hệ số làm thêm theo từng giai đoạn.'
    actions={
      <>
        <IconButton icon='reload' label='Tải lại dữ liệu' variant='secondary' loading={isLoading} onClick={onReload} />
        <Button icon='profile' onClick={onOpenEffectiveRules}>
          Bản đang áp dụng
        </Button>
      </>
    }
  />
)

export default SalaryRuleHeader
