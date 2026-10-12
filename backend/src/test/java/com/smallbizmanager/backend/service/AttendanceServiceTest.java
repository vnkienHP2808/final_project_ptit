package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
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
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.AttendanceTableResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.WorkShift;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;

@ExtendWith(MockitoExtension.class)
class AttendanceServiceTest {

    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    AttendancePeriodRepository attendancePeriodRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    UserRepository userRepository;
    @Mock
    WorkShiftRepository workShiftRepository;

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
        when(attendancePeriodRepository.findById(any())).thenReturn(Optional.empty());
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
    void getTable_thieuThang_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> attendanceService.getTable(null));
        assertEquals("MONTH_REQUIRED", e.getCode());
        assertEquals("Vui lòng chọn tháng chấm công", e.getMessage());
        assertEquals(HttpStatus.BAD_REQUEST, e.getStatus());
    }

    @Test
    void getTable_saiDinhDang_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> attendanceService.getTable("2026-13"));
        assertEquals("INVALID_MONTH", e.getCode());
    }

    @Test
    void saveManual_congVuot1_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        new BigDecimal("1.5"), BigDecimal.ZERO, null, null, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("INVALID_WORK_AMOUNT", e.getCode());
        assertEquals("Số công phải nằm trong khoảng 0–1", e.getMessage());
    }

    @Test
    void saveManual_otAm_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, new BigDecimal("-2"), null, null, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("INVALID_OT_HOURS", e.getCode());
        assertEquals("Số giờ tăng ca không hợp lệ", e.getMessage());
    }

    @Test
    void saveManual_maNvKhongTonTai_baoLoi() {
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("EMPLOYEE_NOT_FOUND", e.getCode());
        assertTrue(e.getMessage().contains("yêu cầu thêm hồ sơ trước"));
    }

    @Test
    void saveManual_bangDaChot_baoLoi() {
        AttendancePeriod period = new AttendancePeriod();
        period.setPeriod("2026-09");
        period.setFinalized(true);
        when(attendancePeriodRepository.findById("2026-09")).thenReturn(Optional.of(period));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("ATTENDANCE_FINALIZED", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    @Test
    void getTable_tinhDungTongCongOtNghi() {
        Employee emp = employee();
        mockTableDeps(emp, List.of(
                record(emp, 1, "1", "2", AttendanceStatus.PRESENT),
                record(emp, 2, "0.5", "0", AttendanceStatus.PRESENT),
                record(emp, 3, "0", "0", AttendanceStatus.LEAVE)));
        AttendanceTableResponse table = attendanceService.getTable("2026-09");
        assertEquals("2026-09", table.month());
        assertEquals(30, table.daysInMonth());
        assertEquals(1, table.rows().size());
        assertEquals(0, new BigDecimal("1.5").compareTo(table.rows().get(0).totalWork()));
        assertEquals(0, new BigDecimal("2").compareTo(table.rows().get(0).totalOt()));
        assertEquals(1, table.rows().get(0).leaveDays());
        assertTrue(table.warnings().isEmpty());
    }

    @Test
    void finalize_chot2Lan_baoLoi() {
        when(userRepository.findById(1L)).thenReturn(Optional.empty());
        AppException e = assertThrows(AppException.class, () -> attendanceService.finalizeMonth("2026-09", 1L));
        assertEquals("USER_NOT_FOUND", e.getCode());
    }

    @Test
    void unlock_bangChuaChot_baoLoi() {
        when(attendancePeriodRepository.findById("2026-09")).thenReturn(Optional.empty());
        AppException e = assertThrows(AppException.class, () -> attendanceService.unlockMonth("2026-09"));
        assertEquals("ATTENDANCE_NOT_FINALIZED", e.getCode());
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
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(employee()));
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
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
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(employee()));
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
    void extractMonth_tenFileMayChamCong_ok() {
        assertEquals(java.time.YearMonth.of(2026, 9),
                attendanceService.extractMonthFromFilename("ZKT0_maychamcong_2026-09.csv"));
        assertEquals(java.time.YearMonth.of(2024, 2),
                attendanceService.extractMonthFromFilename("2024-02.txt"));
    }

    @Test
    void extractMonth_tenFileKhongCoKy_baoLoi() {
        AppException e = assertThrows(AppException.class,
                () -> attendanceService.extractMonthFromFilename("chamcong.csv"));
        assertEquals("INVALID_FILENAME", e.getCode());
    }

    @Test
    void importFile_tronDongDungSai_traPartial() throws Exception {
        String csv = """
                Mã NV;Họ tên;Ngày;Số công;Giờ OT;Trạng thái
                NV-00001;A;2026-09-05;1;2;PRESENT
                NV-XXX;B;2026-09-06;1;0;
                """;
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(employee()));
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        var resp = attendanceService.importFile("may_2026-09.csv",
                new java.io.ByteArrayInputStream(csv.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        assertEquals("PARTIAL", resp.status());
        assertEquals("2026-09", resp.month());
        assertEquals(1, resp.importedCount());
        assertEquals(1, resp.skippedCount());
    }

    @Test
    void importFile_thangDaChot_traFailed() {
        AttendancePeriod period = new AttendancePeriod();
        period.setPeriod("2026-09");
        period.setFinalized(true);
        when(attendancePeriodRepository.findById("2026-09")).thenReturn(Optional.of(period));
        var resp = attendanceService.importFile("may_2026-09.csv",
                new java.io.ByteArrayInputStream("a;b\n1;2\n".getBytes()));
        assertEquals("FAILED", resp.status());
        assertTrue(resp.message().contains("đã chốt"));
    }

    @Test
    void importFile_tenFileKhongCoKy_traFailed() {
        var resp = attendanceService.importFile("chamcong.csv",
                new java.io.ByteArrayInputStream("a;b\n".getBytes()));
        assertEquals("FAILED", resp.status());
        assertTrue(resp.message().contains("kỳ công"));
    }

    private WorkShift defaultShift() {
        WorkShift s = new WorkShift();
        s.setId(1L);
        s.setName("Hanh chinh");
        s.setWorkStart(java.time.LocalTime.of(8, 0));
        s.setWorkEnd(java.time.LocalTime.of(17, 30));
        s.setLunchStart(java.time.LocalTime.of(12, 0));
        s.setLunchEnd(java.time.LocalTime.of(13, 0));
        s.setStandardHours(new BigDecimal("7.5"));
        s.setHalfDayHours(new BigDecimal("4"));
        s.setGraceLateMinutes(10);
        s.setOtMinMinutes(30);
        s.setDefaultShift(true);
        return s;
    }

    private AttendanceService.RawPunchRow punch(int row, String code, String time) {
        return punch(row, code, time, null);
    }

    private AttendanceService.RawPunchRow punch(int row, String code, String time, String dir) {
        java.time.LocalDateTime ts = time == null ? null : java.time.LocalDateTime.parse(time,
                java.time.format.DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"));
        return new AttendanceService.RawPunchRow(row, code, ts, dir);
    }

    private void mockDeriveDeps(WorkShift shift) {
        when(workShiftRepository.findByDefaultShiftTrue()).thenReturn(Optional.of(shift));
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(employee()));
    }

    @Test
    void derive_ngayDu_ca1CongKhongOt() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 12:00:00"),
                punch(4, "NV-00001", "2026-09-01 13:00:00"),
                punch(5, "NV-00001", "2026-09-01 17:30:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        var item = result.items().get(0);
        assertEquals(0, BigDecimal.ONE.compareTo(item.workAmount()));
        assertEquals(0, BigDecimal.ZERO.compareTo(item.otHours()));
        assertEquals(0, item.lateMinutes());
        assertEquals(java.time.LocalTime.of(8, 0), item.checkIn());
        assertEquals(java.time.LocalTime.of(17, 30), item.checkOut());
    }

    @Test
    void derive_nuaNgay_05Cong() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 12:00:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(0, new BigDecimal("0.5").compareTo(result.items().get(0).workAmount()));
    }

    @Test
    void derive_duoiNuaNgay_0Cong() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 10:30:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).workAmount()));
    }

    @Test
    void derive_somMuon_tinhOtLamTron() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 07:00:00"),
                punch(3, "NV-00001", "2026-09-01 18:30:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        // sớm 60 + muộn 60 = 120p -> 2.0h OT; công đủ 7.5h+ -> 1
        assertEquals(0, new BigDecimal("2.0").compareTo(result.items().get(0).otHours()));
        assertEquals(0, BigDecimal.ONE.compareTo(result.items().get(0).workAmount()));
    }

    @Test
    void derive_otDuoiNguong_khongTinh() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 07:50:00"),
                punch(3, "NV-00001", "2026-09-01 17:40:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).otHours()));
    }

    @Test
    void derive_muonTrongGrace_khongGhiMuon() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:05:00"),
                punch(3, "NV-00001", "2026-09-01 17:30:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(0, result.items().get(0).lateMinutes());
    }

    @Test
    void derive_muonQuaGrace_ghiPhutMuon() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:15:00"),
                punch(3, "NV-00001", "2026-09-01 17:30:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(5, result.items().get(0).lateMinutes());
    }

    @Test
    void derive_1LanQuet_cong0TrinhDien() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(punch(2, "NV-00001", "2026-09-01 08:00:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(1, result.singlePunchDays());
        var item = result.items().get(0);
        assertEquals(0, BigDecimal.ZERO.compareTo(item.workAmount()));
        assertEquals("PRESENT", item.status());
    }

    @Test
    void derive_uuTienInOut() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 07:30:00", "OUT"),
                punch(3, "NV-00001", "2026-09-01 08:00:00", "IN"),
                punch(4, "NV-00001", "2026-09-01 17:30:00", "OUT"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        // vào lấy 08:00 (IN), không tính OT sớm từ lần quẹt OUT lúc 07:30
        assertEquals(java.time.LocalTime.of(8, 0), result.items().get(0).checkIn());
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).otHours()));
    }

    @Test
    void derive_caRiengNhanVien_duocDung() {
        WorkShift custom = defaultShift();
        custom.setWorkStart(java.time.LocalTime.of(13, 0));
        custom.setWorkEnd(java.time.LocalTime.of(21, 0));
        Employee emp = employee();
        emp.setShift(custom);
        when(workShiftRepository.findByDefaultShiftTrue()).thenReturn(Optional.of(defaultShift()));
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 13:00:00"),
                punch(3, "NV-00001", "2026-09-01 21:00:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        // ca tối không nghỉ trưa: 8h -> 1 công, không muộn, không OT
        assertEquals(0, BigDecimal.ONE.compareTo(result.items().get(0).workAmount()));
        assertEquals(0, result.items().get(0).lateMinutes());
    }

    @Test
    void derive_loiMaLaNgayKhacThang() {
        mockDeriveDeps(defaultShift());
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
        var punches = List.of(
                punch(2, "NV-XXX", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-10-01 08:00:00"),
                punch(4, "NV-00001", "2026-09-02 08:00:00"),
                punch(5, "NV-00001", "2026-09-02 17:30:00"));
        var result = attendanceService.derive(java.time.YearMonth.of(2026, 9), punches);
        assertEquals(2, result.errors().size());
        assertEquals(1, result.items().size());
    }

    @Test
    void importRawFile_tronDungSai_traPartial() {
        mockDeriveDeps(defaultShift());
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        String csv = """
                Mã NV;Thời gian;Kiểu
                NV-00001;2026-09-05 08:00:00;IN
                NV-00001;2026-09-05 17:30:00;OUT
                NV-XXX;2026-09-06 08:00:00;IN
                NV-XXX;2026-09-06 17:30:00;OUT
                NV-00001;2026-09-07 08:00:00;
                """;
        var resp = attendanceService.importRawFile("raw_2026-09.csv",
                new java.io.ByteArrayInputStream(csv.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        assertEquals("PARTIAL", resp.status());
        assertEquals(2, resp.importedCount());
        assertEquals(2, resp.skippedCount());
        assertTrue(resp.message().contains("thiếu giờ ra"));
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
            when(employeeRepository.findByCodeAndIsDeletedFalse("NV-KHONG-TON-TAI"))
                    .thenReturn(Optional.empty());
            AttendanceImportPreviewResponse preview = attendanceService.previewImport("2026-09", file);
            assertEquals(0, preview.validCount());
            assertEquals(1, preview.errorCount());
            assertTrue(preview.errorRows().get(0).message().contains("không tồn tại"));
        }
    }

    @Test
    void confirmImport_hangLoat_loaiBoDongLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        AttendanceImportConfirmRequest req = new AttendanceImportConfirmRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null),
                new AttendanceUpsertItem("NV-XXX", LocalDate.of(2026, 9, 2),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null)));
        var result = attendanceService.confirmImport(req);
        assertEquals(1, result.importedCount());
        assertEquals(1, result.skippedCount());
    }

    @Test
    void saveManual_giaTriBien0Va1_hopLe() {
        Employee emp = employee();
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        Attendance saved1 = record(emp, 1, "0", "0", AttendanceStatus.ABSENT);
        Attendance saved2 = record(emp, 2, "1", "0", AttendanceStatus.PRESENT);
        mockTableDeps(emp, List.of(saved1, saved2));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ZERO, BigDecimal.ZERO, null, null, null),
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 2),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null)));
        AttendanceTableResponse table = attendanceService.saveManual(req);
        assertEquals(1, table.rows().size());
        // 0 công -> ABSENT, 1 công -> PRESENT
        assertEquals(AttendanceStatus.ABSENT, table.rows().get(0).cells().get(0).status());
        assertEquals(AttendanceStatus.PRESENT, table.rows().get(0).cells().get(1).status());
    }

    @Test
    void saveManual_ngayKhacThang_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 10, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null)));
        AppException e = assertThrows(AppException.class, () -> attendanceService.saveManual(req));
        assertEquals("DATE_OUT_OF_MONTH", e.getCode());
    }

    @Test
    void saveManual_trangThaiSai_baoLoi() {
        Employee emp = employee();
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, "XYZ", null, null)));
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
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        mockTableDeps(emp, List.of());
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        BigDecimal.ONE, BigDecimal.ZERO, null, null, null),
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 1),
                        new BigDecimal("0.5"), new BigDecimal("2"), null, null, null)));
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
    void finalize_thangSaiDinhDang_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> attendanceService.finalizeMonth("09-2026", 1L));
        assertEquals("INVALID_MONTH", e.getCode());
    }

    @Test
    void getTable_thangNhuan29Ngay_ok() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        AttendanceTableResponse table = attendanceService.getTable("2024-02");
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
            when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(employee()));
            when(employeeRepository.findByCodeAndIsDeletedFalse("NV-XXX")).thenReturn(Optional.empty());
            AttendanceImportPreviewResponse preview = attendanceService.previewImport("2026-09", file);
            assertEquals(2, preview.validCount());
            assertEquals(4, preview.errorCount());
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 3));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 4));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 6));
            assertTrue(preview.errorRows().stream().anyMatch(r -> r.rowNumber() == 7));
        }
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
