import type { ReactNode } from 'react'
import {
  BankOutlined,
  CalculatorOutlined,
  ClockCircleOutlined,
  FieldTimeOutlined,
  SafetyCertificateOutlined
} from '@ant-design/icons'
import type { SalaryRuleType } from '@/shared/types/salary-rule.type'

const SALARY_RULE_TYPE_ICONS: Record<SalaryRuleType, ReactNode> = {
  MINIMUM_WAGE: <BankOutlined />,
  INSURANCE: <SafetyCertificateOutlined />,
  TAX: <CalculatorOutlined />,
  OVERTIME: <FieldTimeOutlined />,
  WORK: <ClockCircleOutlined />
}

export default SALARY_RULE_TYPE_ICONS
