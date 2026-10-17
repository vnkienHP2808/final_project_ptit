package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockMultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendanceMonth;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceMonthRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

@ExtendWith(MockitoExtension.class)
class AttendanceServiceTest {

    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    AttendanceMonthRepository attendanceMonthRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    PayrollLockChecker payrollLockChecker;

    @InjectMocks
    AttendanceService attendanceService;

    private Employee employee() {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        return e;
    }

    private void mockTableDeps(Employee emp, List<Attendance> records) {
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(records);
        when(attendanceMonthRepository.findById(any())).thenReturn(Optional.empty());
        when(payrollLockChecker.isLocked(any())).thenReturn(false);
    }

    private Attendance record(Employee emp, int day, String work, String ot, AttendanceStatus status) {
        Attendance a = new Attendance();
        a.setEmployee(emp);
        a.setWorkDate(LocalDate.of(2026, 9, day));
        a.setWorkAmount(new BigDecimal(work));
        a.setOtHours(new BigDecimal(ot));
        a.setStatus(status);
        return a;
    }

    @Test
    void getTable_khongTruyenThang_macDinhThangHienTai() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable(null);
        assertEquals(java.time.YearMonth.now().toString(), table.month());
    }

    @Test
    void getTable_saiDinhDang_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> attendanceService.getTable("2026-13"));
        assertEquals("INVALID_MONTH", e.getCode());
    }

    @Test
    void saveManual_congVuot1_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        new BigDecimal("1.5"), BigDecimal.ZERO, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("INVALID_WORK_AMOUNT", e.getCode());
        assertEquals("Số công phải nằm trong khoảng 0–1", e.getMessage());
    }

    @Test
    void saveManual_otAm_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, new BigDecimal("-2"), null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("INVALID_OT_HOURS", e.getCode());
        assertEquals("Số giờ tăng ca không hợp lệ", e.getMessage());
    }

    @Test
    void saveManual_maNvKhongTonTai_baoLoi() {
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of());
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("EMPLOYEE_NOT_FOUND", e.getCode());
        assertTrue(e.getMessage().contains("yêu cầu thêm hồ sơ trước"));
    }

    @Test
    void saveManual_thangDaCoLuongDuyet_baoLoi() {
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("PAYROLL_LOCKED", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    @Test
    void confirmImport_thangDaCoLuongDuyet_baoLoi() {
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AppException e = assertThrows(AppException.class, () -> attendanceService.confirmImport(
                new AttendanceImportConfirmRequest("2026-09", List.of(
                        new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                                BigDecimal.ONE, BigDecimal.ZERO, null)))));
        assertEquals("PAYROLL_LOCKED", e.getCode());
    }

    @Test
    void getTable_baoKhoaKhiDaCoLuongDuyet() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        var table = attendanceService.getTable("2026-09");
        assertTrue(table.locked());
    }

    @Test
    void getTable_chuaCoLuongKhongKhoa() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable("2026-09");
        assertFalse(table.locked());
    }

    @Test
    void getTable_tinhDungTongCongOtNghi() {
        Employee emp = employee();
        mockTableDeps(emp, List.of(
                record(emp, 1, "1", "2", AttendanceStatus.PRESENT),
                record(emp, 2, "0.5", "0", AttendanceStatus.PRESENT),
                record(emp, 3, "0", "0", AttendanceStatus.LEAVE)));
        var table = attendanceService.getTable("2026-09");
        assertEquals("2026-09", table.month());
        assertEquals(30, table.daysInMonth());
        assertEquals(1, table.rows().size());
        assertEquals(0, new BigDecimal("1.5").compareTo(table.rows().get(0).totalWork()));
        assertEquals(0, new BigDecimal("2").compareTo(table.rows().get(0).totalOt()));
        assertEquals(1, table.rows().get(0).leaveDays());
        assertTrue(table.warnings().isEmpty());
    }

    @Test
    void previewImport_saiDinhDangFile_baoLoi() {
        MockMultipartFile file = new MockMultipartFile("file", "chamcong.pdf",
                "application/pdf", "hello".getBytes());
        AppException e = assertThrows(AppException.class,
                () -> attendanceService.previewImport("2026-09", file));
        assertEquals("INVALID_FILE_FORMAT", e.getCode());
        assertEquals("Vui lòng upload file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", e.getMessage());
    }

    @Test
    void previewImport_fileCsvPhanCachChamPhay_ok() {
        String csv = """
                Mã NV;Họ tên;Ngày (yyyy-MM-dd);Số công (0-1);Giờ OT;Trạng thái
                NV-00001;Nguyen Van A;2026-09-05;1;1.5;PRESENT
                NV-XXX;Ai Do;2026-09-06;1;0;
                NV-00001;Nguyen Van A;2026-09-07;2;0;

                """;
        MockMultipartFile file = new MockMultipartFile("file", "chamcong.csv", "text/csv",
                csv.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AttendanceImportPreviewResponse preview = attendanceService.previewImport("2026-09", file);
        assertEquals(1, preview.validCount());
        assertEquals(2, preview.errorCount());
        assertEquals(0, new BigDecimal("1.5").compareTo(preview.validRows().get(0).otHours()));
    }

    @Test
    void previewImport_fileTxtTabCoBom_ok() {
        String txt = "\uFEFFMã NV\tHọ tên\tNgày\tSố công\tGiờ OT\tTrạng thái\n"
                + "NV-00001\tNguyen Van A\t15/09/2026\t0.5\t2\tPRESENT\n";
        MockMultipartFile file = new MockMultipartFile("file", "maychamcong.txt", "text/plain",
                txt.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AttendanceImportPreviewResponse preview = attendanceService.previewImport("2026-09", file);
        assertEquals(1, preview.validCount());
        assertEquals(0, preview.errorCount());
        assertEquals(LocalDate.of(2026, 9, 15), preview.validRows().get(0).workDate());
        assertEquals(0, new BigDecimal("0.5").compareTo(preview.validRows().get(0).workAmount()));
    }

    @Test
    void previewImport_fileCsvRong_baoLoi() {
        MockMultipartFile file = new MockMultipartFile("file", "rong.csv", "text/csv", new byte[0]);
        AppException e = assertThrows(AppException.class,
                () -> attendanceService.previewImport("2026-09", file));
        assertEquals("EMPTY_FILE", e.getCode());
    }

    @Test
    void previewImport_dongLoiMaNv_hienThiDongLoi() throws Exception {
        try (org.apache.poi.xssf.usermodel.XSSFWorkbook wb = new org.apache.poi.xssf.usermodel.XSSFWorkbook();
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream()) {
            org.apache.poi.ss.usermodel.Sheet sheet = wb.createSheet("ChamCong");
            org.apache.poi.ss.usermodel.Row header = sheet.createRow(0);
            for (int i = 0; i < 6; i++) {
                header.createCell(i).setCellValue("H" + i);
            }
            org.apache.poi.ss.usermodel.Row row = sheet.createRow(1);
            row.createCell(0).setCellValue("NV-KHONG-TON-TAI");
            row.createCell(2).setCellValue("2026-09-01");
            row.createCell(3).setCellValue(1);
            row.createCell(4).setCellValue(0);
            wb.write(out);
            MockMultipartFile file = new MockMultipartFile("file", "chamcong.xlsx",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", out.toByteArray());
            when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of());
            AttendanceImportPreviewResponse preview = attendanceService.previewImport("2026-09", file);
            assertEquals(0, preview.validCount());
            assertEquals(1, preview.errorCount());
            assertTrue(preview.errorRows().get(0).message().contains("không tồn tại"));
        }
    }

    @Test
    void confirmImport_hangLoat_loaiBoDongLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        AttendanceImportConfirmRequest req = new AttendanceImportConfirmRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null),
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 2),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        var result = attendanceService.confirmImport(req);
        assertEquals(1, result.importedCount());
        assertEquals(1, result.skippedCount());
    }

    @Test
    void saveManual_giaTriBien0Va1_hopLe() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        Attendance saved1 = record(emp, 1, "0", "0", AttendanceStatus.ABSENT);
        Attendance saved2 = record(emp, 2, "1", "0", AttendanceStatus.PRESENT);
        mockTableDeps(emp, List.of(saved1, saved2));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ZERO, BigDecimal.ZERO, null),
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 2),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        var table = attendanceService.saveManual(req);
        assertEquals(1, table.rows().size());
        // 0 công -> ABSENT, 1 công -> PRESENT
        assertEquals(AttendanceStatus.ABSENT, table.rows().get(0).cells().get(0).status());
        assertEquals(AttendanceStatus.PRESENT, table.rows().get(0).cells().get(1).status());
    }

    @Test
    void saveManual_ngayKhacThang_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 10, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("DATE_OUT_OF_MONTH", e.getCode());
    }

    @Test
    void saveManual_trangThaiSai_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, "XYZ")));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("INVALID_STATUS", e.getCode());
    }

    @Test
    void saveManual_danhSachRong_baoLoi() {
        AppException e = assertThrows(AppException.class,
                () -> attendanceService.saveManual(new AttendanceSaveRequest("2026-09", List.of())));
        assertEquals("EMPTY_ITEMS", e.getCode());
    }

    @Test
    void saveManual_trungNgay_dongSauGhiDe() {
        Employee emp = employee();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        mockTableDeps(emp, List.of());
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null),
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        new BigDecimal("0.5"), new BigDecimal("2"), null)));
        attendanceService.saveManual(req);
        org.mockito.Mockito.verify(attendanceRepository, org.mockito.Mockito.times(2)).save(any(Attendance.class));
    }

    @Test
    void confirmImport_danhSachRong_baoLoi() {
        AppException e = assertThrows(AppException.class,
                () -> attendanceService.confirmImport(new AttendanceImportConfirmRequest("2026-09", List.of())));
        assertEquals("EMPTY_ITEMS", e.getCode());
    }

    @Test
    void getTable_thangNhuan29Ngay_ok() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable("2024-02");
        assertEquals(29, table.daysInMonth());
        assertEquals(29, table.rows().get(0).cells().size());
        // chưa chấm ngày nào -> vắng toàn bộ
        assertEquals(29, table.rows().get(0).absentDays());
    }

    @Test
    void previewImport_fileXlsCu_tronDongDungSai() throws Exception {
        try (org.apache.poi.hssf.usermodel.HSSFWorkbook wb = new org.apache.poi.hssf.usermodel.HSSFWorkbook();
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream()) {
            org.apache.poi.ss.usermodel.Sheet sheet = wb.createSheet("ChamCong");
            org.apache.poi.ss.usermodel.Row header = sheet.createRow(0);
            for (int i = 0; i < 6; i++) {
                header.createCell(i).setCellValue("H" + i);
            }
            // dòng 2: hợp lệ
            row(sheet, 1, "NV-00001", "2026-09-05", 1, 1.5, "PRESENT");
            // dòng 3: mã NV lạ
            row(sheet, 2, "NV-XXX", "2026-09-06", 1, 0, null);
            // dòng 4: công vượt 1
            row(sheet, 3, "NV-00001", "2026-09-07", 2, 0, null);
            // dòng 5: ngày dd/MM/yyyy + ô công/OT trống (mặc định 1/0)
            org.apache.poi.ss.usermodel.Row r5 = sheet.createRow(4);
            r5.createCell(0).setCellValue("NV-00001");
            r5.createCell(2).setCellValue("15/09/2026");
            // dòng 6: trạng thái sai
            row(sheet, 5, "NV-00001", "2026-09-08", 1, 0, "XYZ");
            // dòng 7: ngày khác tháng
            row(sheet, 6, "NV-00001", "2026-10-01", 1, 0, null);
            // dòng 8: trống hoàn toàn (bỏ qua)
            sheet.createRow(7);
            wb.write(out);
            MockMultipartFile file = new MockMultipartFile("file", "chamcong.xls",
                    "application/vnd.ms-excel", out.toByteArray());
            when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
            AttendanceImportPreviewResponse preview = attendanceService.previewImport("2026-09", file);
            assertEquals(2, preview.validCount());
            assertEquals(4, preview.errorCount());
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 3));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 4));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 6));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 7));
        }
    }

    @Test
    void getTable_chuaNhapNgayCongChuan_macDinh26() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable("2026-09");
        assertEquals(26, table.standardDays());
    }

    @Test
    void getTable_hienThiNgayCongChuanDaNhap() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        AttendanceMonth month = new AttendanceMonth();
        month.setPeriod("2026-09");
        month.setStandardDays(24);
        when(attendanceMonthRepository.findById("2026-09")).thenReturn(Optional.of(month));
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(false);
        var table = attendanceService.getTable("2026-09");
        assertEquals(24, table.standardDays());
    }

    @Test
    void updateStandardDays_luuMoi_vaTraVeBangMoi() {
        java.util.concurrent.atomic.AtomicReference<AttendanceMonth> stored =
                new java.util.concurrent.atomic.AtomicReference<>();
        when(attendanceMonthRepository.findById("2026-09"))
                .thenAnswer(i -> Optional.ofNullable(stored.get()));
        when(attendanceMonthRepository.save(any(AttendanceMonth.class)))
                .thenAnswer(i -> {
                    AttendanceMonth m = i.getArgument(0);
                    stored.set(m);
                    return m;
                });
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(employee()));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        var table = attendanceService.updateStandardDays(
                new AttendanceStandardDaysRequest("2026-09", 24));
        org.mockito.Mockito.verify(attendanceMonthRepository).save(any(AttendanceMonth.class));
        assertEquals("2026-09", stored.get().getPeriod());
        assertEquals(24, table.standardDays());
    }

    @Test
    void updateStandardDays_ngoaiKhoang_baoLoi() {
        for (int days : new int[]{0, 32}) {
            AppException e = assertThrows(AppException.class, () -> attendanceService.updateStandardDays(
                    new AttendanceStandardDaysRequest("2026-09", days)));
            assertEquals("INVALID_STANDARD_DAYS", e.getCode());
            assertEquals(HttpStatus.BAD_REQUEST, e.getStatus());
        }
    }

    @Test
    void updateStandardDays_thangDaCoLuongDuyet_baoLoi() {
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        AppException e = assertThrows(AppException.class, () -> attendanceService.updateStandardDays(
                new AttendanceStandardDaysRequest("2026-09", 24)));
        assertEquals("PAYROLL_LOCKED", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    @Test
    void saveManual_thangKhoaNhungDongSai_traLoiInputTruoc() {
        // tháng khóa nhưng dòng gửi lên sai: phải báo lỗi dòng, không phải PAYROLL_LOCKED
        org.mockito.Mockito.lenient().when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        new BigDecimal("1.5"), BigDecimal.ZERO, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("INVALID_WORK_AMOUNT", e.getCode());
    }

    @Test
    void saveManual_duaLapUnique_tra409() {
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        org.mockito.Mockito.doThrow(new org.springframework.dao.DataIntegrityViolationException("dup"))
                .when(attendanceRepository).flush();
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("DUPLICATE_ATTENDANCE", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    @Test
    void getTable_otVuotTran_canhBao() {
        Employee emp = employee();
        mockTableDeps(emp, List.of(record(emp, 1, "1", "45", AttendanceStatus.PRESENT)));
        var table = attendanceService.getTable("2026-09");
        assertTrue(table.warnings().stream()
                .anyMatch(w -> w.contains("vượt trần 40 giờ/tháng")));
    }

    @Test
    void confirmImport_giuSoDongGocCuaFe() {
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(employee()));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        AttendanceImportConfirmRequest req = new AttendanceImportConfirmRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 5),
                        BigDecimal.ONE, BigDecimal.ZERO, null, 42),
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 6),
                        BigDecimal.ONE, BigDecimal.ZERO, null, 43)));
        var result = attendanceService.confirmImport(req);
        assertEquals(1, result.importedCount());
        assertEquals(1, result.skippedCount());
        // lỗi phải giữ số dòng gốc FE gửi lên (43), không đánh lại 1..N
        assertEquals(43, result.errors().get(0).rowNumber());
    }

    private void row(org.apache.poi.ss.usermodel.Sheet sheet, int idx, String code,
            String date, double work, double ot, String status) {
        org.apache.poi.ss.usermodel.Row r = sheet.createRow(idx);
        r.createCell(0).setCellValue(code);
        r.createCell(2).setCellValue(date);
        r.createCell(3).setCellValue(work);
        r.createCell(4).setCellValue(ot);
        if (status != null) {
            r.createCell(5).setCellValue(status);
        }
    }
}
