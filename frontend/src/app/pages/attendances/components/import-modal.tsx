import { Alert, Button, Modal, Table, Upload } from 'antd'
import type { TableColumnsType } from 'antd'
import dayjs from 'dayjs'
import { useEffect, useState } from 'react'
import useNotificationHook from '@/shared/hook/useNotificationHook'
import attendanceService from '@/shared/services/attendance.service'
import type {
  AttendanceImportErrorRow,
  AttendanceImportPreview,
  AttendanceImportResult,
  AttendanceUpsertItem
} from '@/shared/types/attendance.type'
import { getErrorMessage } from '@/shared/utils/error.util'

interface ImportModalProps {
  open: boolean
  month: string
  onClose: () => void
  onImported: () => void
}

const validRowColumns: TableColumnsType<AttendanceUpsertItem> = [
  { title: 'Dòng', dataIndex: 'rowNumber', width: 60 },
  { title: 'Mã NV', dataIndex: 'employeeCode', width: 110 },
  { title: 'Ngày', dataIndex: 'workDate', width: 100, render: (value: string) => dayjs(value).format('DD/MM/YYYY') },
  { title: 'Công', dataIndex: 'workAmount', width: 64, render: (value: number | null) => value ?? '-' },
  { title: 'OT', dataIndex: 'otHours', width: 64, render: (value: number | null) => value ?? '-' },
  { title: 'Trạng thái', dataIndex: 'status', render: (value: string | null) => value ?? '-' }
]

const errorRowColumns: TableColumnsType<AttendanceImportErrorRow> = [
  { title: 'Dòng', dataIndex: 'rowNumber', width: 60 },
  { title: 'Mã NV', dataIndex: 'employeeCode', width: 110, render: (value: string | null) => value ?? '-' },
  {
    title: 'Ngày',
    dataIndex: 'workDate',
    width: 100,
    render: (value: string | null) => (value ? dayjs(value).format('DD/MM/YYYY') : '-')
  },
  { title: 'Lỗi', dataIndex: 'message' }
]

const ImportModal = ({ open, month, onClose, onImported }: ImportModalProps) => {
  const { showSuccess, showError } = useNotificationHook()
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<AttendanceImportPreview | null>(null)
  const [result, setResult] = useState<AttendanceImportResult | null>(null)
  const [downloading, setDownloading] = useState(false)
  const [previewing, setPreviewing] = useState(false)
  const [confirming, setConfirming] = useState(false)

  useEffect(() => {
    if (open) {
      setFile(null)
      setPreview(null)
      setResult(null)
    }
  }, [open])

  const handleDownloadTemplate = async () => {
    setDownloading(true)
    try {
      const response = await attendanceService.downloadTemplate(month)
      const url = URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = `cham-cong-${month}.xlsx`
      link.click()
      URL.revokeObjectURL(url)
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setDownloading(false)
    }
  }

  const handlePreview = async () => {
    if (!file) return
    setPreviewing(true)
    try {
      const response = await attendanceService.previewImport(month, file)
      setPreview(response.data.data)
      if (response.data.data.errorCount > 0) {
        showError(`Có ${response.data.data.errorCount} dòng lỗi, xem chi tiết bên dưới`)
      } else {
        showSuccess('File hợp lệ, có thể xác nhận nhập')
      }
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setPreviewing(false)
    }
  }

  const handleConfirm = async () => {
    if (!preview || preview.validRows.length === 0) return
    setConfirming(true)
    try {
      const response = await attendanceService.confirmImport({ month, rows: preview.validRows })
      setResult(response.data.data)
      showSuccess(response.data.message)
      onImported()
    } catch (error) {
      showError(getErrorMessage(error))
    } finally {
      setConfirming(false)
    }
  }

  return (
    <Modal
      title={`Nhập chấm công từ Excel/CSV — tháng ${month}`}
      open={open}
      onCancel={onClose}
      width={760}
      footer={[
        <Button key='close' onClick={onClose}>
          Đóng
        </Button>,
        <Button key='preview' onClick={handlePreview} loading={previewing} disabled={!file}>
          Xem trước
        </Button>,
        <Button
          key='confirm'
          type='primary'
          onClick={handleConfirm}
          loading={confirming}
          disabled={!preview || preview.validRows.length === 0}
        >
          Xác nhận nhập
        </Button>
      ]}
    >
      <div className='mb-3 flex items-center justify-between'>
        <span className='text-sm text-slate-500'>Tải file mẫu, điền số công rồi tải lên để xem trước.</span>
        <Button onClick={handleDownloadTemplate} loading={downloading}>
          Tải file mẫu
        </Button>
      </div>

      <Upload.Dragger
        key={open ? 'upload-open' : 'upload-closed'}
        accept='.xlsx,.xls,.csv,.txt'
        maxCount={1}
        beforeUpload={(selected) => {
          setFile(selected)
          setPreview(null)
          setResult(null)
          return false // chặn upload tự động, chờ bấm "Xem trước"
        }}
        onRemove={() => {
          setFile(null)
          setPreview(null)
          setResult(null)
        }}
      >
        <p className='text-sm text-slate-600'>Kéo thả file vào đây hoặc bấm để chọn</p>
        <p className='text-xs text-slate-400'>Hỗ trợ .xlsx, .xls, .csv, .txt</p>
      </Upload.Dragger>

      {preview && (
        <div className='mt-4'>
          <Alert
            type={preview.errorCount > 0 ? 'warning' : 'success'}
            showIcon
            message={`Hợp lệ ${preview.validCount} dòng, lỗi ${preview.errorCount} dòng`}
          />
          {preview.validRows.length > 0 && (
            <Table<AttendanceUpsertItem>
              className='mt-2'
              size='small'
              rowKey='rowNumber'
              columns={validRowColumns}
              dataSource={preview.validRows}
              pagination={false}
              scroll={{ y: 200 }}
            />
          )}
          {preview.errorRows.length > 0 && (
            <Table<AttendanceImportErrorRow>
              className='mt-2'
              size='small'
              rowKey={(row) => row.rowNumber}
              columns={errorRowColumns}
              dataSource={preview.errorRows}
              pagination={false}
              scroll={{ y: 160 }}
            />
          )}
        </div>
      )}

      {result && (
        <div className='mt-4'>
          <Alert
            type={result.errors.length > 0 ? 'warning' : 'success'}
            showIcon
            message={`Đã nhập ${result.importedCount} dòng, bỏ qua ${result.skippedCount} dòng`}
          />
          {result.errors.length > 0 && (
            <Table<AttendanceImportErrorRow>
              className='mt-2'
              size='small'
              rowKey={(row) => row.rowNumber}
              columns={errorRowColumns}
              dataSource={result.errors}
              pagination={false}
              scroll={{ y: 160 }}
            />
          )}
        </div>
      )}
    </Modal>
  )
}

export default ImportModal
