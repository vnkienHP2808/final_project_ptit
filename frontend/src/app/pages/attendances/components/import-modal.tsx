import dayjs from 'dayjs'
import { useEffect, useState } from 'react'
import { Alert, Button, DataTable, Dialog, FileUpload, type DataColumn } from '@/shared/design-system'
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

// Chỉ nhận file Excel (spec Đợt 5 §3)
// Như bản cũ: backend đọc cả Excel và CSV/TXT
const IMPORT_ACCEPT = '.xlsx,.xls,.csv,.txt'

const validRowColumns: DataColumn<AttendanceUpsertItem>[] = [
  { key: 'rowNumber', title: 'Dòng', width: 60, align: 'num', render: (row) => row.rowNumber ?? '-' },
  {
    key: 'employeeCode',
    title: 'Mã NV',
    width: 110,
    render: (row) => <span className='sb-mono'>{row.employeeCode}</span>
  },
  { key: 'workDate', title: 'Ngày', width: 100, render: (row) => dayjs(row.workDate).format('DD/MM/YYYY') },
  { key: 'workAmount', title: 'Công', width: 64, align: 'num', render: (row) => row.workAmount ?? '-' },
  { key: 'otHours', title: 'OT', width: 64, align: 'num', render: (row) => row.otHours ?? '-' },
  { key: 'status', title: 'Trạng thái', render: (row) => row.status ?? '-' }
]

const errorRowColumns: DataColumn<AttendanceImportErrorRow>[] = [
  { key: 'rowNumber', title: 'Dòng', width: 60, align: 'num' },
  {
    key: 'employeeCode',
    title: 'Mã NV',
    width: 110,
    render: (row) => (row.employeeCode ? <span className='sb-mono'>{row.employeeCode}</span> : '-')
  },
  {
    key: 'workDate',
    title: 'Ngày',
    width: 100,
    render: (row) => (row.workDate ? dayjs(row.workDate).format('DD/MM/YYYY') : '-')
  },
  { key: 'message', title: 'Lỗi' }
]

const validRowKey = (row: AttendanceUpsertItem) => row.rowNumber ?? `${row.employeeCode}|${row.workDate}`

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

  const handleFilesChange = (files: File[]) => {
    // chưa gửi lên ngay, chờ bấm "Xem trước"
    setFile(files[0] ?? null)
    setPreview(null)
    setResult(null)
  }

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
    <Dialog
      open={open}
      title={`Nhập chấm công từ Excel/CSV — tháng ${month}`}
      size='lg'
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Đóng</Button>
          <Button onClick={handlePreview} loading={previewing} disabled={!file}>
            Xem trước
          </Button>
          <Button
            variant='primary'
            onClick={handleConfirm}
            loading={confirming}
            disabled={!preview || preview.validRows.length === 0}
          >
            Xác nhận nhập
          </Button>
        </>
      }
    >
      <div className='mb-3 flex items-center justify-between gap-3'>
        <span className='text-text-muted text-sm'>Tải file mẫu, điền số công rồi tải lên để xem trước.</span>
        <Button icon='download' onClick={handleDownloadTemplate} loading={downloading}>
          Tải file mẫu
        </Button>
      </div>

      <FileUpload
        accept={IMPORT_ACCEPT}
        files={file ? [file] : []}
        onChange={handleFilesChange}
        hint='Hỗ trợ .xlsx, .xls, .csv, .txt'
      />

      {preview && (
        <div className='mt-4 flex flex-col gap-2'>
          <Alert
            tone={preview.errorCount > 0 ? 'warning' : 'success'}
            title={`Hợp lệ ${preview.validCount} dòng, lỗi ${preview.errorCount} dòng`}
          />
          {preview.validRows.length > 0 && (
            <DataTable<AttendanceUpsertItem>
              compact
              maxHeight={200}
              rowKey={validRowKey}
              columns={validRowColumns}
              rows={preview.validRows}
            />
          )}
          {preview.errorRows.length > 0 && (
            <DataTable<AttendanceImportErrorRow>
              compact
              maxHeight={160}
              rowKey='rowNumber'
              columns={errorRowColumns}
              rows={preview.errorRows}
            />
          )}
        </div>
      )}

      {result && (
        <div className='mt-4 flex flex-col gap-2'>
          <Alert
            tone={result.errors.length > 0 ? 'warning' : 'success'}
            title={`Đã nhập ${result.importedCount} dòng, bỏ qua ${result.skippedCount} dòng`}
          />
          {result.errors.length > 0 && (
            <DataTable<AttendanceImportErrorRow>
              compact
              maxHeight={160}
              rowKey='rowNumber'
              columns={errorRowColumns}
              rows={result.errors}
            />
          )}
        </div>
      )}
    </Dialog>
  )
}

export default ImportModal
