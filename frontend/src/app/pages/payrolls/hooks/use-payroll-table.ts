import { useEffect, useState } from 'react'
import dayjs, { type Dayjs } from 'dayjs'
import payrollService from '@/shared/services/payroll.service'
import type { PayrollTable } from '@/shared/types/payroll.type'
import { getErrorMessage } from '@/shared/utils/error.util'
import { getPayrollStage } from '../payroll.util'

const usePayrollTable = () => {
  const [month, setMonth] = useState<Dayjs>(dayjs())
  const [table, setTable] = useState<PayrollTable | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  const monthStr = month.format('YYYY-MM')

  useEffect(() => {
    let isCancelled = false

    const fetchTable = async () => {
      setIsLoading(true)
      setLoadError(null)
      try {
        const response = await payrollService.getTable(monthStr)
        if (!isCancelled) setTable(response.data.data)
      } catch (error) {
        if (!isCancelled) {
          setTable(null)
          setLoadError(getErrorMessage(error))
        }
      } finally {
        if (!isCancelled) setIsLoading(false)
      }
    }

    void fetchTable()
    return () => {
      isCancelled = true
    }
  }, [monthStr, reloadKey])

  const reload = () => setReloadKey((key) => key + 1)

  return {
    month,
    monthStr,
    setMonth,
    table,
    stage: getPayrollStage(table),
    isLoading,
    loadError,
    reload
  }
}

export default usePayrollTable
