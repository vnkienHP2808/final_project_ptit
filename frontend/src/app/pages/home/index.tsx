import { Avatar, Card, Flex, Tag, Typography } from 'antd'
import {
  DashboardOutlined,
  InboxOutlined,
  ProfileOutlined,
  ShopOutlined,
  ShoppingCartOutlined,
  TeamOutlined,
  UserOutlined
} from '@ant-design/icons'
import useAuthenHook from '@/shared/hook/useAuthenHook'
import { ROLE_LABELS } from '@/shared/constants/role.constant'
import { formatDate } from '@/shared/utils/date.util'
import { DATE_FORMAT_ENUM } from '@/shared/types/date.type'
import dayjs from 'dayjs'
import type { ReactNode } from 'react'

interface ModuleTileProps {
  title: string
  description: string
  icon: ReactNode
}

// Ô phân hệ: chỉ báo sắp ra mắt, chưa bấm được nên không giả lập hiệu ứng hover như nút
const ModuleTile = ({ title, description, icon }: ModuleTileProps) => {
  return (
    <Card className='!shadow-sm'>
      <Flex vertical gap={8}>
        <Flex align='center' gap={12}>
          <Flex align='center' justify='center' className='size-10 rounded-lg bg-blue-50 text-blue-600'>
            {icon}
          </Flex>
          <Typography.Text strong>{title}</Typography.Text>
          <Tag color='default' className='ml-auto text-[11px]'>
            Sắp ra mắt
          </Tag>
        </Flex>
        <Typography.Text type='secondary' className='text-sm'>
          {description}
        </Typography.Text>
      </Flex>
    </Card>
  )
}

const HomePage = () => {
  const { user } = useAuthenHook()

  if (!user) return null

  const roles = user.roles.map((role) => ROLE_LABELS[role]).join(', ')

  return (
    <div className='mx-auto flex max-w-6xl flex-col gap-6'>
      <Card>
        <Flex align='center' gap={16} wrap>
          <Avatar icon={<UserOutlined />} size={52} className='!bg-blue-600' />
          <Flex vertical gap={2}>
            <Typography.Title level={4} className='!mb-0'>
              Xin chào, {user.fullName}
            </Typography.Title>
            <Flex align='center' gap={8} wrap>
              <Typography.Text type='secondary'>{roles}</Typography.Text>
              <span className='text-slate-300'>•</span>
              <Typography.Text type='secondary'>
                {formatDate(dayjs(), DATE_FORMAT_ENUM.DD_MM_YYYY_HH_MM)}
              </Typography.Text>
            </Flex>
          </Flex>
        </Flex>
      </Card>

      <div className='grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3'>
        <ModuleTile
          title='Sản phẩm'
          description='Quản lý hàng hoá, biến thể và giá bán'
          icon={<ShopOutlined className='text-lg' />}
        />
        <ModuleTile
          title='Hoá đơn'
          description='Bán hàng tại quầy và xuất hoá đơn'
          icon={<ProfileOutlined className='text-lg' />}
        />
        <ModuleTile
          title='Đơn mua hàng'
          description='Đặt hàng nhà cung cấp và nhập kho'
          icon={<ShoppingCartOutlined className='text-lg' />}
        />
        <ModuleTile
          title='Kiểm kê'
          description='Chốt số lượng tồn kho theo định kỳ'
          icon={<InboxOutlined className='text-lg' />}
        />
        <ModuleTile
          title='Nhân sự & chấm công'
          description='Quản lý nhân viên, chấm công và đơn nghỉ phép'
          icon={<TeamOutlined className='text-lg' />}
        />
        <ModuleTile
          title='Thống kê'
          description='Doanh thu, tồn kho và dashboard tổng quan'
          icon={<DashboardOutlined className='text-lg' />}
        />
      </div>
    </div>
  )
}
export default HomePage
