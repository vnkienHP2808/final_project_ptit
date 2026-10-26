import http from '@/shared/services/http.service'
import type {
  AttendanceHoliday,
  AttendanceHolidayRequest,
  AttendanceImportConfirmRequest,
  AttendanceImportPreview,
  AttendanceImportResult,
  AttendanceSaveRequest,
  AttendanceStandardDaysRequest,
  AttendanceTable,
  AttendanceWeeklyRestRequest
} from '@/shared/types/attendance.type'
import type { ApiResponse } from '@/shared/types/http.type'

const attendanceService = {
  getTable: (month: string) => http.get<ApiResponse<AttendanceTable>>('/attendances', { params: { month } }),

  saveManual: (payload: AttendanceSaveRequest) => http.put<ApiResponse<AttendanceTable>>('/attendances', payload),

  updateStandardDays: (payload: AttendanceStandardDaysRequest) =>
    http.put<ApiResponse<AttendanceTable>>('/attendances/standard-days', payload),

  // month chỉ quyết định bảng trả về; cấu hình nghỉ hằng tuần là cấu hình toàn công ty
  updateWeeklyRest: (month: string, payload: AttendanceWeeklyRestRequest) =>
    http.put<ApiResponse<AttendanceTable>>('/attendances/weekly-rest', payload, { params: { month } }),

  updateHolidays: (payload: AttendanceHolidayRequest) =>
    http.put<ApiResponse<AttendanceTable>>('/attendances/holidays', payload),

  getHolidaySuggestions: (month: string) =>
    http.get<ApiResponse<AttendanceHoliday[]>>('/attendances/holiday-suggestions', { params: { month } }),

  downloadTemplate: (month: string) =>
    http.get<Blob>('/attendances/template', { params: { month }, responseType: 'blob' }),

  // Không tự đặt Content-Type để trình duyệt tự thêm boundary cho multipart
  previewImport: (month: string, file: File) => {
    const formData = new FormData()
    formData.append('file', file)
    return http.post<ApiResponse<AttendanceImportPreview>>('/attendances/import-preview', formData, {
      params: { month },
      headers: { 'Content-Type': undefined }
    })
  },

  confirmImport: (payload: AttendanceImportConfirmRequest) =>
    http.post<ApiResponse<AttendanceImportResult>>('/attendances/import-confirm', payload)
}

export default attendanceService
