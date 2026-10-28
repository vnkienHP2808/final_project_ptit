import { Button, Flex, Tag, Tooltip, Typography } from 'antd'
import { DashboardOutlined, InfoCircleOutlined, ReloadOutlined } from '@ant-design/icons'
import dayjs from 'dayjs'

interface DashboardHeaderProps {
  fullName: string
  isRefreshing: boolean
  onRefresh: () => void
}

const DashboardHeader = ({ fullName, isRefreshing, onRefresh }: DashboardHeaderProps) => (
  <div className='flex flex-wrap items-start justify-between gap-4'>
    <Flex align='flex-start' gap={12} className='min-w-0'>
      <Flex
        align='center'
        justify='center'
        className='size-12 shrink-0 rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-400 text-2xl text-white shadow-lg shadow-indigo-200'
      >
        <DashboardOutlined />
      </Flex>
      <div className='min-w-0'>
        <Typography.Title level={3} className='!mb-0'>
          Tổng quan doanh nghiệp
        </Typography.Title>
        <Typography.Text className='!mt-1 block text-sm text-slate-500'>
          Xin chào <span className='font-medium text-slate-700'>{fullName}</span> · {dayjs().format('DD/MM/YYYY')}
        </Typography.Text>
      </div>
    </Flex>

    <Flex align='center' gap={8} wrap='wrap'>
      <Tooltip title='Số liệu dashboard được cache 10 phút. Bấm làm mới để xóa cache và tải lại từ cơ sở dữ liệu.'>
        <Tag icon={<InfoCircleOutlined />} className='!mr-0 !cursor-help'>
          Cache 10 phút
        </Tag>
      </Tooltip>
      <Button type='primary' icon={<ReloadOutlined />} loading={isRefreshing} onClick={onRefresh}>
        Làm mới dữ liệu
      </Button>
    </Flex>
  </div>
)

export type { DashboardHeaderProps }
export default DashboardHeader
