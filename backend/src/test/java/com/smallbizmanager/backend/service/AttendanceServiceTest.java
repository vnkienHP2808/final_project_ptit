package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.dto.request.AttendanceHolidayItem;
import com.smallbizmanager.backend.dto.request.AttendanceHolidayRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;
import com.smallbizmanager.backend.dto.request.AttendanceWeeklyRestRequest;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendanceMonth;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.DayType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceMonthRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;

@ExtendWith(MockitoExtension.class)
class AttendanceServiceTest {

    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    AttendanceMonthRepository attendanceMonthRepository;
    @Mock
    CompanyInfoRepository companyInfoRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    PayrollLockChecker payrollLockChecker;

    AttendanceCalendarService attendanceCalendarService;
    AttendanceService attendanceService;

    @BeforeEach
    void setUp() {
        attendanceCalendarService = new AttendanceCalendarService(attendanceMonthRepository,
                attendanceRepository, companyInfoRepository, payrollLockChecker);
        attendanceService = new AttendanceService(attendanceRepository, employeeRepository,
                payrollLockChecker, attendanceCalendarService);
    }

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

    private AttendanceMonth monthWith(String period, int standardDays, String holidaysJson) {
        AttendanceMonth month = new AttendanceMonth();
        month.setPeriod(period);
        month.setStandardDays(standardDays);
        month.setHolidaysJson(holidaysJson);
        return month;
    }

    private CompanyInfo company(String weeklyRestDays) {
        CompanyInfo company = new CompanyInfo();
        company.setWeeklyRestDays(weeklyRestDays);
        return company;
    }

    // ---------- đọc bảng công ----------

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
    void getTable_thangNhuan29Ngay_ok() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable("2024-02");
        assertEquals(29, table.daysInMonth());
        assertEquals(29, table.rows().get(0).cells().size());
        // chưa chấm ngày nào -> vắng 25 ngày; 4 ngày Chủ nhật không phải đi làm nên không tính vắng
        assertEquals(25, table.rows().get(0).absentDays());
        assertEquals(25, table.standardDays());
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
    void getTable_otNgayThuongVuotTran_canhBaoTranNgay() {
        Employee emp = employee();
        mockTableDeps(emp, List.of(record(emp, 1, "1", "5", AttendanceStatus.PRESENT)));
        var table = attendanceService.getTable("2026-09");
        assertTrue(table.warnings().stream()
                .anyMatch(w -> w.contains("vượt trần ngày thường (tối đa 4 giờ/ngày)")));
    }

    @Test
    void getTable_otNgayThuongDungTran_khongCanhBao() {
        Employee emp = employee();
        mockTableDeps(emp, List.of(record(emp, 1, "1", "4", AttendanceStatus.PRESENT)));
        var table = attendanceService.getTable("2026-09");
        assertTrue(table.warnings().stream().noneMatch(w -> w.contains("vượt trần ngày")));
    }

    @Test
    void getTable_otNgayNghiHangTuanVuotTran_canhBaoTranNgay() {
        Employee emp = employee();
        // 6/9/2026 là Chủ nhật: trần ngày nghỉ hằng tuần là 8 giờ
        mockTableDeps(emp, List.of(record(emp, 6, "0", "9", AttendanceStatus.PRESENT)));
        var table = attendanceService.getTable("2026-09");
        assertTrue(table.warnings().stream()
                .anyMatch(w -> w.contains("vượt trần ngày nghỉ hằng tuần (tối đa 8 giờ/ngày)")));
    }

    @Test
    void getTable_otNgayLeVuotTran_canhBaoTranNgay() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any()))
                .thenReturn(List.of(record(emp, 2, "1", "10", AttendanceStatus.HOLIDAY)));
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-02\",\"name\":\"Quốc khánh\"}]")));
        var table = attendanceService.getTable("2026-09");
        assertTrue(table.warnings().stream()
                .anyMatch(w -> w.contains("vượt trần ngày lễ (tối đa 8 giờ/ngày)")));
    }

    @Test
    void getTable_congNgayNghiTuan_quyDoiThanhTangCa() {
        Employee emp = employee();
        // 6/9/2026 là Chủ nhật (ngày nghỉ mặc định): 1 công nhập vào ngày nghỉ = 8 giờ tăng ca
        mockTableDeps(emp, List.of(record(emp, 6, "1", "0", AttendanceStatus.PRESENT)));
        var table = attendanceService.getTable("2026-09");
        assertEquals(0, BigDecimal.ZERO.compareTo(table.rows().get(0).totalWork()));
        assertEquals(0, new BigDecimal("8").compareTo(table.rows().get(0).totalOt()));
        assertTrue(table.warnings().stream().anyMatch(w -> w.contains("quy đổi")));
    }

    @Test
    void getTable_chuaNhapNgayCongChuan_tuTinh26() {
        Employee emp = employee();
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable("2026-09");
        assertEquals(26, table.standardDays());
        assertEquals(List.of(DayOfWeek.SUNDAY), table.weeklyRestDays());
    }

    @Test
    void getTable_nghiThu7VaChuNhat_tuTinh22Ngay() {
        Employee emp = employee();
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.of(company("SATURDAY,SUNDAY")));
        mockTableDeps(emp, List.of());
        var table = attendanceService.getTable("2026-09");
        assertEquals(22, table.standardDays());
        assertEquals(List.of(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY), table.weeklyRestDays());
        // 30 ngày - 8 ngày nghỉ tuần = 22 ngày phải đi làm
        assertEquals(22, table.rows().get(0).absentDays());
    }

    @Test
    void getTable_hienThiNgayCongChuanDaNhap() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 24, "[]")));
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(false);
        var table = attendanceService.getTable("2026-09");
        assertEquals(24, table.standardDays());
    }

    // ---------- ngày lễ ----------

    @Test
    void getTable_ngayLe_hienThiHOLIDAY_vaTuTao1Cong() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-02\",\"name\":\"Quốc khánh\"}]")));
        var table = attendanceService.getTable("2026-09");

        assertEquals(1, table.holidays().size());
        var holidayCell = table.rows().get(0).cells().get(1); // 2/9
        assertEquals(DayType.HOLIDAY, holidayCell.dayType());
        assertEquals(AttendanceStatus.HOLIDAY, holidayCell.status());
        assertEquals(0, BigDecimal.ONE.compareTo(holidayCell.workAmount()));
        // 30 ngày - 4 Chủ nhật - 1 ngày lễ = 25 ngày vắng (lễ không tính vắng)
        assertEquals(25, table.rows().get(0).absentDays());
        verify(attendanceRepository).save(any(Attendance.class));
    }

    @Test
    void getTable_ngayLeTrungChuNhat_hienThiLeNhungKhongCongThem() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-06\",\"name\":\"Lễ trùng Chủ nhật\"}]")));
        var table = attendanceService.getTable("2026-09");

        var sundayCell = table.rows().get(0).cells().get(5); // 6/9 là Chủ nhật
        assertEquals(DayType.HOLIDAY, sundayCell.dayType());
        assertNull(sundayCell.status());
        // lương tháng đã trả ngày nghỉ tuần nên không cộng thêm công lễ
        verify(attendanceRepository, never()).save(any(Attendance.class));
        assertEquals(26, table.rows().get(0).absentDays());
    }

    @Test
    void getTable_thangKhoa_khongTaoCongLe() {
        Employee emp = employee();
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-02\",\"name\":\"Quốc khánh\"}]")));
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        var table = attendanceService.getTable("2026-09");

        assertTrue(table.locked());
        verify(attendanceRepository, never()).save(any(Attendance.class));
        verify(attendanceMonthRepository, never()).insertIfAbsent(any(), anyInt());
    }

    @Test
    void updateHolidays_luuLich_vaTraVeBangMoi() {
        Employee emp = employee();
        AttendanceMonth month = monthWith("2026-09", 26, "[]");
        when(attendanceMonthRepository.findById("2026-09")).thenReturn(Optional.of(month));
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());

        var table = attendanceService.updateHolidays(new AttendanceHolidayRequest("2026-09",
                List.of(new AttendanceHolidayItem(LocalDate.of(2026, 9, 2), "Quốc khánh"))));

        assertTrue(month.getHolidaysJson().contains("2026-09-02"));
        assertEquals(1, table.holidays().size());
        assertEquals(AttendanceStatus.HOLIDAY, table.rows().get(0).cells().get(1).status());
        verify(attendanceMonthRepository).save(month);
    }

    @Test
    void suggestHolidays_thang2_2026_goiYTet5Ngay() {
        List<AttendanceHolidayResponse> suggestions = attendanceService.suggestHolidays("2026-02");
        assertEquals(5, suggestions.size());
        assertEquals(List.of(
                LocalDate.of(2026, 2, 16),
                LocalDate.of(2026, 2, 17),
                LocalDate.of(2026, 2, 18),
                LocalDate.of(2026, 2, 19),
                LocalDate.of(2026, 2, 20)),
                suggestions.stream().map(AttendanceHolidayResponse::date).toList());
        assertTrue(suggestions.stream().allMatch(h -> h.name().contains("Tết")));
    }

    @Test
    void suggestHolidays_thang4_2026_goiYGioToVa30Thang4() {
        List<AttendanceHolidayResponse> suggestions = attendanceService.suggestHolidays("2026-04");
        assertEquals(2, suggestions.size());
        assertEquals(LocalDate.of(2026, 4, 26), suggestions.get(0).date());
        assertEquals("Giỗ Tổ Hùng Vương", suggestions.get(0).name());
        assertEquals(LocalDate.of(2026, 4, 30), suggestions.get(1).date());
    }

    @Test
    void suggestHolidays_thang9_2026_goiYQuocKhanh2Ngay() {
        List<AttendanceHolidayResponse> suggestions = attendanceService.suggestHolidays("2026-09");
        assertEquals(2, suggestions.size());
        assertEquals(LocalDate.of(2026, 9, 2), suggestions.get(0).date());
        assertEquals(LocalDate.of(2026, 9, 3), suggestions.get(1).date());
    }

    // ---------- lưu chấm công tay ----------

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
    void saveManual_oTrongNgayNghiTuan_xoaBanGhiKhongTinhVang() {
        Employee emp = employee();
        Attendance existing = record(emp, 6, "1", "0", AttendanceStatus.PRESENT);
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(1L, LocalDate.of(2026, 9, 6)))
                .thenReturn(Optional.of(existing));
        mockTableDeps(emp, List.of());
        // 6/9 là Chủ nhật: ô trống gửi lên (0 công, 0 OT, không trạng thái) = xoá bản ghi cũ
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 6),
                        BigDecimal.ZERO, BigDecimal.ZERO, null)));
        attendanceService.saveManual(req);
        verify(attendanceRepository).delete(existing);
        verify(attendanceRepository, never()).save(any(Attendance.class));
    }

    @Test
    void saveManual_chiCoOtNgayNghiTuan_khongTinhVang() {
        Employee emp = employee();
        AtomicReference<Attendance> saved = new AtomicReference<>();
        when(employeeRepository.findByCodeInAndIsDeletedFalse(any())).thenReturn(List.of(emp));
        when(attendanceRepository.findByEmployeeIdAndWorkDate(any(), any())).thenReturn(Optional.empty());
        when(attendanceRepository.save(any(Attendance.class))).thenAnswer(i -> {
            saved.set(i.getArgument(0));
            return i.getArgument(0);
        });
        mockTableDeps(emp, List.of());
        AttendanceSaveRequest req = new AttendanceSaveRequest("2026-09", List.of(
                new AttendanceUpsertItem("NV-00001", LocalDate.of(2026, 9, 6),
                        BigDecimal.ZERO, new BigDecimal("2"), null)));
        attendanceService.saveManual(req);
        assertEquals(AttendanceStatus.PRESENT, saved.get().getStatus());
        assertEquals(0, BigDecimal.ZERO.compareTo(saved.get().getWorkAmount()));
        assertEquals(0, new BigDecimal("2").compareTo(saved.get().getOtHours()));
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
        verify(attendanceRepository, org.mockito.Mockito.times(2)).save(any(Attendance.class));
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

    // ---------- cấu hình lịch ----------

    @Test
    void updateStandardDays_luuMoi_vaTraVeBangMoi() {
        AtomicReference<AttendanceMonth> stored = new AtomicReference<>();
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
        verify(attendanceMonthRepository).save(any(AttendanceMonth.class));
        assertEquals("2026-09", stored.get().getPeriod());
        assertEquals(24, table.standardDays());
    }

    @Test
    void updateStandardDays_guiNull_tinhLaiTheoLich() {
        AttendanceMonth month = monthWith("2026-09", 20, "[]");
        when(attendanceMonthRepository.findById("2026-09")).thenReturn(Optional.of(month));
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(employee()));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        var table = attendanceService.updateStandardDays(
                new AttendanceStandardDaysRequest("2026-09", null));
        assertEquals(26, month.getStandardDays());
        assertEquals(26, table.standardDays());
    }

    @Test
    void updateStandardDays_ngoaiKhoang_baoLoi() {
        for (int days : new int[] { 0, 32 }) {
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
    void updateWeeklyRest_luuCsv_vaCapNhatBang() {
        CompanyInfo company = company("SUNDAY");
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.of(company));
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(employee()));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(List.of());
        var table = attendanceService.updateWeeklyRest(
                new AttendanceWeeklyRestRequest(List.of(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY)), "2026-09");
        assertEquals("SATURDAY,SUNDAY", company.getWeeklyRestDays());
        verify(companyInfoRepository).save(company);
        assertEquals(22, table.standardDays());
        assertEquals(List.of(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY), table.weeklyRestDays());
    }

    @Test
    void updateWeeklyRest_danhSachRong_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> attendanceService.updateWeeklyRest(
                new AttendanceWeeklyRestRequest(List.of()), "2026-09"));
        assertEquals("INVALID_WEEKLY_REST", e.getCode());
    }

    @Test
    void updateWeeklyRest_chuaCoHoSoCongTy_baoLoi() {
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.empty());
        AppException e = assertThrows(AppException.class, () -> attendanceService.updateWeeklyRest(
                new AttendanceWeeklyRestRequest(List.of(DayOfWeek.SUNDAY)), "2026-09"));
        assertEquals("COMPANY_NOT_CONFIGURED", e.getCode());
        assertEquals(HttpStatus.NOT_FOUND, e.getStatus());
    }
}
