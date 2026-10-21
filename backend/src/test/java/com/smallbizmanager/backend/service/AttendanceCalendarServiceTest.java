package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.dto.request.AttendanceHolidayItem;
import com.smallbizmanager.backend.dto.request.AttendanceHolidayRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceWeeklyRestRequest;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.AttendanceMonth;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceMonthRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;

@ExtendWith(MockitoExtension.class)
class AttendanceCalendarServiceTest {

    @Mock
    AttendanceMonthRepository attendanceMonthRepository;
    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    CompanyInfoRepository companyInfoRepository;
    @Mock
    PayrollLockChecker payrollLockChecker;

    AttendanceCalendarService calendarService;

    @BeforeEach
    void setUp() {
        calendarService = new AttendanceCalendarService(attendanceMonthRepository,
                attendanceRepository, companyInfoRepository, payrollLockChecker);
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

    private Employee employee(long id, String code, LocalDate startDate) {
        Employee e = new Employee();
        e.setId(id);
        e.setCode(code);
        e.setFullName("NV " + code);
        e.setStartDate(startDate);
        return e;
    }

    private Attendance holidayRecord(Employee emp, LocalDate date, String ot) {
        Attendance a = new Attendance();
        a.setEmployee(emp);
        a.setWorkDate(date);
        a.setWorkAmount(BigDecimal.ONE);
        a.setOtHours(new BigDecimal(ot));
        a.setStatus(AttendanceStatus.HOLIDAY);
        return a;
    }

    // ---------- đọc lịch tháng ----------

    @Test
    void monthCalendar_chuaCauHinh_macDinhNghiChuNhat_26Ngay() {
        when(attendanceMonthRepository.findById("2026-09")).thenReturn(Optional.empty());
        var calendar = calendarService.monthCalendar(YearMonth.of(2026, 9));
        assertEquals(26, calendar.standardDays());
        assertEquals(Set.of(DayOfWeek.SUNDAY), calendar.weeklyRestDays());
        assertTrue(calendar.holidays().isEmpty());
    }

    @Test
    void monthCalendar_nghiThu7VaChuNhat_22Ngay() {
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.of(company("SATURDAY,SUNDAY")));
        when(attendanceMonthRepository.findById("2026-09")).thenReturn(Optional.empty());
        var calendar = calendarService.monthCalendar(YearMonth.of(2026, 9));
        assertEquals(22, calendar.standardDays());
        assertEquals(Set.of(DayOfWeek.SATURDAY, DayOfWeek.SUNDAY), calendar.weeklyRestDays());
    }

    @Test
    void monthCalendar_docDuocLichLeTuJson() {
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-02\",\"name\":\"Quốc khánh\"}]")));
        var calendar = calendarService.monthCalendar(YearMonth.of(2026, 9));
        assertEquals(1, calendar.holidays().size());
        assertEquals(LocalDate.of(2026, 9, 2), calendar.holidays().get(0).date());
        assertEquals("Quốc khánh", calendar.holidays().get(0).name());
    }

    @Test
    void monthCalendar_jsonHong_boQuaKhongSap() {
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26, "{khong-phai-json")));
        var calendar = calendarService.monthCalendar(YearMonth.of(2026, 9));
        assertTrue(calendar.holidays().isEmpty());
    }

    // ---------- cấu hình lịch ----------

    @Test
    void updateWeeklyRest_luuCsv_daSapXep() {
        CompanyInfo company = company("SUNDAY");
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.of(company));
        calendarService.updateWeeklyRest(
                new AttendanceWeeklyRestRequest(List.of(DayOfWeek.SUNDAY, DayOfWeek.SATURDAY)));
        assertEquals("SATURDAY,SUNDAY", company.getWeeklyRestDays());
        verify(companyInfoRepository).save(company);
    }

    @Test
    void updateWeeklyRest_danhSachRong_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> calendarService.updateWeeklyRest(
                new AttendanceWeeklyRestRequest(List.of())));
        assertEquals("INVALID_WEEKLY_REST", e.getCode());
        assertEquals(HttpStatus.BAD_REQUEST, e.getStatus());
    }

    @Test
    void updateWeeklyRest_chuaCoHoSoCongTy_baoLoi() {
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.empty());
        AppException e = assertThrows(AppException.class, () -> calendarService.updateWeeklyRest(
                new AttendanceWeeklyRestRequest(List.of(DayOfWeek.SUNDAY))));
        assertEquals("COMPANY_NOT_CONFIGURED", e.getCode());
        assertEquals(HttpStatus.NOT_FOUND, e.getStatus());
    }

    @Test
    void updateStandardDays_thangKhoa_baoLoi() {
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        AppException e = assertThrows(AppException.class, () -> calendarService.updateStandardDays(
                new AttendanceStandardDaysRequest("2026-09", 24)));
        assertEquals("PAYROLL_LOCKED", e.getCode());
    }

    // ---------- ngày lễ ----------

    @Test
    void updateHolidays_chuaCoThang_taoMoiVoiNgayCongChuanTuTinh() {
        when(attendanceMonthRepository.findById("2026-09")).thenReturn(Optional.empty());
        calendarService.updateHolidays(new AttendanceHolidayRequest("2026-09",
                List.of(new AttendanceHolidayItem(LocalDate.of(2026, 9, 2), "Quốc khánh"))));
        var saved = org.mockito.ArgumentCaptor.forClass(AttendanceMonth.class);
        verify(attendanceMonthRepository).save(saved.capture());
        assertEquals("2026-09", saved.getValue().getPeriod());
        assertEquals(26, saved.getValue().getStandardDays());
        assertTrue(saved.getValue().getHolidaysJson().contains("2026-09-02"));
    }

    @Test
    void updateHolidays_boTick_xoaCongLeChuaAiSua() {
        Employee emp = employee(1L, "NV-00001", LocalDate.of(2026, 1, 1));
        Attendance untouched = holidayRecord(emp, LocalDate.of(2026, 9, 2), "0");
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-02\",\"name\":\"Quốc khánh\"}]")));
        when(attendanceRepository.findByWorkDateBetween(LocalDate.of(2026, 9, 2), LocalDate.of(2026, 9, 2)))
                .thenReturn(List.of(untouched));

        calendarService.updateHolidays(new AttendanceHolidayRequest("2026-09", List.of()));

        verify(attendanceRepository).delete(untouched);
    }

    @Test
    void updateHolidays_boTick_giuCongLeNvDaSua() {
        Employee emp = employee(1L, "NV-00001", LocalDate.of(2026, 1, 1));
        // NV có tăng ca ngày lễ -> không xóa dữ liệu của họ
        Attendance edited = holidayRecord(emp, LocalDate.of(2026, 9, 2), "2");
        when(attendanceMonthRepository.findById("2026-09"))
                .thenReturn(Optional.of(monthWith("2026-09", 26,
                        "[{\"date\":\"2026-09-02\",\"name\":\"Quốc khánh\"}]")));
        when(attendanceRepository.findByWorkDateBetween(LocalDate.of(2026, 9, 2), LocalDate.of(2026, 9, 2)))
                .thenReturn(List.of(edited));

        calendarService.updateHolidays(new AttendanceHolidayRequest("2026-09", List.of()));

        verify(attendanceRepository, never()).delete(any(Attendance.class));
    }

    @Test
    void updateHolidays_ngayNgoaiThang_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> calendarService.updateHolidays(
                new AttendanceHolidayRequest("2026-09", List.of(
                        new AttendanceHolidayItem(LocalDate.of(2026, 10, 1), "Sai tháng")))));
        assertEquals("DATE_OUT_OF_MONTH", e.getCode());
    }

    @Test
    void updateHolidays_trungNgay_baoLoi() {
        AppException e = assertThrows(AppException.class, () -> calendarService.updateHolidays(
                new AttendanceHolidayRequest("2026-09", List.of(
                        new AttendanceHolidayItem(LocalDate.of(2026, 9, 2), "Quốc khánh"),
                        new AttendanceHolidayItem(LocalDate.of(2026, 9, 2), "Trùng")))));
        assertEquals("DUPLICATE_HOLIDAY", e.getCode());
    }

    @Test
    void updateHolidays_thangKhoa_baoLoi() {
        when(payrollLockChecker.isLocked("2026-09")).thenReturn(true);
        AppException e = assertThrows(AppException.class, () -> calendarService.updateHolidays(
                new AttendanceHolidayRequest("2026-09", List.of())));
        assertEquals("PAYROLL_LOCKED", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    // ---------- tự tạo công ngày lễ ----------

    @Test
    void syncHolidayRecords_tao1CongChoNvDangLam() {
        Employee working = employee(1L, "NV-00001", LocalDate.of(2026, 1, 1));
        Employee future = employee(2L, "NV-00002", LocalDate.of(2026, 9, 5));
        var calendar = new AttendanceCalendarService.MonthCalendar(26, Set.of(DayOfWeek.SUNDAY),
                List.of(new AttendanceHolidayResponse(LocalDate.of(2026, 9, 2), "Quốc khánh")));
        Map<String, Attendance> records = new HashMap<>();

        calendarService.syncHolidayRecords(calendar, List.of(working, future), records);

        assertEquals(1, records.size());
        Attendance created = records.get("1|2026-09-02");
        assertEquals(AttendanceStatus.HOLIDAY, created.getStatus());
        assertEquals(0, BigDecimal.ONE.compareTo(created.getWorkAmount()));
        verify(attendanceRepository).save(created);
    }

    @Test
    void syncHolidayRecords_leTrungNgayNghiTuan_khongTaoCong() {
        Employee emp = employee(1L, "NV-00001", LocalDate.of(2026, 1, 1));
        // 6/9/2026 là Chủ nhật: lương tháng đã trả ngày nghỉ tuần
        var calendar = new AttendanceCalendarService.MonthCalendar(26, Set.of(DayOfWeek.SUNDAY),
                List.of(new AttendanceHolidayResponse(LocalDate.of(2026, 9, 6), "Lễ trùng Chủ nhật")));
        Map<String, Attendance> records = new HashMap<>();

        calendarService.syncHolidayRecords(calendar, List.of(emp), records);

        assertTrue(records.isEmpty());
        verify(attendanceRepository, never()).save(any(Attendance.class));
    }

    @Test
    void syncHolidayRecords_daBiDanhVang_chuyenThanhHOLIDAY() {
        Employee emp = employee(1L, "NV-00001", LocalDate.of(2026, 1, 1));
        Attendance absent = new Attendance();
        absent.setEmployee(emp);
        absent.setWorkDate(LocalDate.of(2026, 9, 2));
        absent.setWorkAmount(BigDecimal.ZERO);
        absent.setOtHours(BigDecimal.ZERO);
        absent.setStatus(AttendanceStatus.ABSENT);
        Map<String, Attendance> records = new HashMap<>(Map.of("1|2026-09-02", absent));
        var calendar = new AttendanceCalendarService.MonthCalendar(26, Set.of(DayOfWeek.SUNDAY),
                List.of(new AttendanceHolidayResponse(LocalDate.of(2026, 9, 2), "Quốc khánh")));

        calendarService.syncHolidayRecords(calendar, List.of(emp), records);

        assertEquals(AttendanceStatus.HOLIDAY, absent.getStatus());
        assertEquals(0, BigDecimal.ONE.compareTo(absent.getWorkAmount()));
        verify(attendanceRepository).save(absent);
    }

    @Test
    void syncHolidayRecords_nvCoLamThat_giuNguyenCongOt() {
        Employee emp = employee(1L, "NV-00001", LocalDate.of(2026, 1, 1));
        Attendance worked = new Attendance();
        worked.setEmployee(emp);
        worked.setWorkDate(LocalDate.of(2026, 9, 2));
        worked.setWorkAmount(BigDecimal.ONE);
        worked.setOtHours(new BigDecimal("3"));
        worked.setStatus(AttendanceStatus.PRESENT);
        Map<String, Attendance> records = new HashMap<>(Map.of("1|2026-09-02", worked));
        var calendar = new AttendanceCalendarService.MonthCalendar(26, Set.of(DayOfWeek.SUNDAY),
                List.of(new AttendanceHolidayResponse(LocalDate.of(2026, 9, 2), "Quốc khánh")));

        calendarService.syncHolidayRecords(calendar, List.of(emp), records);

        assertEquals(AttendanceStatus.PRESENT, worked.getStatus());
        assertEquals(0, new BigDecimal("3").compareTo(worked.getOtHours()));
        verify(attendanceRepository, never()).save(any(Attendance.class));
    }

    // ---------- gợi ý ngày lễ ----------

    @Test
    void suggestHolidays_caNam2026_du11NgayTheoLuat() {
        int total = 0;
        for (int month = 1; month <= 12; month++) {
            total += calendarService.suggestHolidays(YearMonth.of(2026, month)).size();
        }
        // Điều 112 BLLĐ 2019: 11 ngày lễ hưởng nguyên lương
        assertEquals(11, total);
    }

    @Test
    void suggestHolidays_thang2_2026_tet5Ngay() {
        List<AttendanceHolidayResponse> suggestions = calendarService.suggestHolidays(YearMonth.of(2026, 2));
        assertEquals(5, suggestions.size());
        assertEquals(LocalDate.of(2026, 2, 16), suggestions.get(0).date());
        assertEquals(LocalDate.of(2026, 2, 20), suggestions.get(4).date());
    }

    @Test
    void suggestHolidays_thang4_2026_gioToVa30Thang4() {
        List<AttendanceHolidayResponse> suggestions = calendarService.suggestHolidays(YearMonth.of(2026, 4));
        assertEquals(2, suggestions.size());
        assertEquals(LocalDate.of(2026, 4, 26), suggestions.get(0).date());
        assertEquals("Giỗ Tổ Hùng Vương", suggestions.get(0).name());
        assertEquals(LocalDate.of(2026, 4, 30), suggestions.get(1).date());
    }

    @Test
    void suggestHolidays_thang1_2026_chiTetDuongLich() {
        List<AttendanceHolidayResponse> suggestions = calendarService.suggestHolidays(YearMonth.of(2026, 1));
        assertEquals(1, suggestions.size());
        assertEquals(LocalDate.of(2026, 1, 1), suggestions.get(0).date());
    }
}
