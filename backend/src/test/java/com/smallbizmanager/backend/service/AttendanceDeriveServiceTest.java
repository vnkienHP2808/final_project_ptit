package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.YearMonth;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.WorkShift;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;

@ExtendWith(MockitoExtension.class)
class AttendanceDeriveServiceTest {

    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    WorkShiftRepository workShiftRepository;
    @Mock
    PublicHolidayRepository publicHolidayRepository;

    @InjectMocks
    AttendanceDeriveService deriveService;

    private Employee employee() {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van A");
        return e;
    }

    private WorkShift defaultShift() {
        WorkShift s = new WorkShift();
        s.setId(1L);
        s.setName("Hanh chinh");
        s.setWorkStart(LocalTime.of(8, 0));
        s.setWorkEnd(LocalTime.of(17, 30));
        s.setLunchStart(LocalTime.of(12, 0));
        s.setLunchEnd(LocalTime.of(13, 0));
        s.setStandardHours(new BigDecimal("7.5"));
        s.setHalfDayHours(new BigDecimal("4"));
        s.setGraceLateMinutes(10);
        s.setOtMinMinutes(30);
        s.setDefaultShift(true);
        return s;
    }

    private AttendanceDeriveService.RawPunchRow punch(int row, String code, String time) {
        return punch(row, code, time, null);
    }

    private AttendanceDeriveService.RawPunchRow punch(int row, String code, String time, String dir) {
        LocalDateTime ts = time == null ? null : LocalDateTime.parse(time,
                DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"));
        return new AttendanceDeriveService.RawPunchRow(row, code, ts, dir);
    }

    private void mockDeriveDeps(WorkShift shift) {
        when(workShiftRepository.findByDefaultShiftTrue()).thenReturn(Optional.of(shift));
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(employee()));
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
    }

    @Test
    void derive_ngayDu_ca1CongKhongOt() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 12:00:00"),
                punch(4, "NV-00001", "2026-09-01 13:00:00"),
                punch(5, "NV-00001", "2026-09-01 17:30:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        var item = result.items().get(0);
        assertEquals(0, BigDecimal.ONE.compareTo(item.workAmount()));
        assertEquals(0, BigDecimal.ZERO.compareTo(item.otHours()));
        assertEquals(0, item.lateMinutes());
        assertEquals(LocalTime.of(8, 0), item.checkIn());
        assertEquals(LocalTime.of(17, 30), item.checkOut());
    }

    @Test
    void derive_ngayLe_tuDongDanhHoliday() {
        mockDeriveDeps(defaultShift());
        PublicHoliday h = new PublicHoliday();
        h.setHolidayDate(LocalDate.of(2026, 9, 2));
        h.setName("Lễ");
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of(h));
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-02 08:00:00"),
                punch(3, "NV-00001", "2026-09-02 17:30:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        assertEquals("HOLIDAY", result.items().get(0).status());
        assertEquals(0, BigDecimal.ONE.compareTo(result.items().get(0).workAmount()));
    }

    @Test
    void derive_nuaNgay_05Cong() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 12:00:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(0, new BigDecimal("0.5").compareTo(result.items().get(0).workAmount()));
    }

    @Test
    void derive_duoiNuaNgay_0Cong() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 10:30:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).workAmount()));
    }

    @Test
    void derive_somMuon_tinhOtLamTron() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 07:00:00"),
                punch(3, "NV-00001", "2026-09-01 18:30:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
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
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).otHours()));
    }

    @Test
    void derive_muonTrongGrace_khongGhiMuon() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:05:00"),
                punch(3, "NV-00001", "2026-09-01 17:30:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(0, result.items().get(0).lateMinutes());
    }

    @Test
    void derive_muonQuaGrace_ghiPhutMuon() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:15:00"),
                punch(3, "NV-00001", "2026-09-01 17:30:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(5, result.items().get(0).lateMinutes());
    }

    @Test
    void derive_1LanQuet_cong0TrinhDien() {
        mockDeriveDeps(defaultShift());
        var punches = List.of(punch(2, "NV-00001", "2026-09-01 08:00:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(1, result.singlePunchDays());
        var item = result.items().get(0);
        assertEquals(0, BigDecimal.ZERO.compareTo(item.workAmount()));
        assertEquals("PRESENT", item.status());
    }

    @Test
    void derive_uuTienInOut() {        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 07:30:00", "OUT"),
                punch(3, "NV-00001", "2026-09-01 08:00:00", "IN"),
                punch(4, "NV-00001", "2026-09-01 17:30:00", "OUT"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        // vào lấy 08:00 (IN), không tính OT sớm từ lần quẹt OUT lúc 07:30
        assertEquals(LocalTime.of(8, 0), result.items().get(0).checkIn());
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).otHours()));
    }

    @Test
    void derive_toiLamThem_tachOtDem() {
        // Ca ngày 08:00–18:30 rồi OT đến 23:00: OT 5,5h, trong đó 1h rơi vào khung đêm
        mockDeriveDeps(defaultShift());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 08:00:00"),
                punch(3, "NV-00001", "2026-09-01 23:00:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        var item = result.items().get(0);
        assertEquals(0, new BigDecimal("5.5").compareTo(item.otHours()));
        assertEquals(0, new BigDecimal("1").compareTo(item.nightOtHours()));
        assertEquals(0, BigDecimal.ZERO.compareTo(item.nightHours()));
    }

    @Test
    void derive_caQuaDem_gomQuetCungNgayCong() {
        // Ca đêm 22:00–06:00: vào 21:50, ra 06:10 hôm sau vẫn cùng 1 ngày công,
        // đủ 8h (trừ ca không nghỉ trưa) = 1 công, 8h đêm thường
        WorkShift night = defaultShift();
        night.setWorkStart(LocalTime.of(22, 0));
        night.setWorkEnd(LocalTime.of(6, 0));
        night.setLunchStart(null);
        night.setLunchEnd(null);
        night.setStandardHours(new BigDecimal("8"));
        Employee emp = employee();
        emp.setShift(night);
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 21:50:00"),
                punch(3, "NV-00001", "2026-09-02 06:10:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        var item = result.items().get(0);
        assertEquals(LocalDate.of(2026, 9, 1), item.workDate());
        assertEquals(0, BigDecimal.ONE.compareTo(item.workAmount()));
        assertEquals(0, BigDecimal.ZERO.compareTo(item.otHours()));
        assertEquals(0, new BigDecimal("8").compareTo(item.nightHours()));
        assertEquals(0, BigDecimal.ZERO.compareTo(item.nightOtHours()));
    }

    @Test
    void derive_caQuaDem_quẹtRaSangMung1ThuocThangTruoc() {
        // Ca đêm 31/08 21:50 → 01/09 06:10: quẹt ra rạng sáng mùng 1 vẫn thuộc
        // công 31/08 (không bị loại khỏi tháng 8), đủ 8h = 1 công
        WorkShift night = defaultShift();
        night.setWorkStart(LocalTime.of(22, 0));
        night.setWorkEnd(LocalTime.of(6, 0));
        night.setLunchStart(null);
        night.setLunchEnd(null);
        night.setStandardHours(new BigDecimal("8"));
        Employee emp = employee();
        emp.setShift(night);
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        var punches = List.of(
                punch(2, "NV-00001", "2026-08-31 21:50:00"),
                punch(3, "NV-00001", "2026-09-01 06:10:00"));
        var result = deriveService.derive(YearMonth.of(2026, 8), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        var item = result.items().get(0);
        assertEquals(LocalDate.of(2026, 8, 31), item.workDate());
        assertEquals(0, BigDecimal.ONE.compareTo(item.workAmount()));
        assertEquals(0, BigDecimal.ZERO.compareTo(item.otHours()));
    }

    @Test
    void derive_caQuaDem_quẹtLeSauNuaDemVeNgayHomTruoc() {
        // Ca đêm chỉ quẹt 1 lần lúc 01:00 02/09: dòng công 0 ghi về ngày 01/09
        // (ca hôm trước) thay vì 02/09
        WorkShift night = defaultShift();
        night.setWorkStart(LocalTime.of(22, 0));
        night.setWorkEnd(LocalTime.of(6, 0));
        night.setLunchStart(null);
        night.setLunchEnd(null);
        night.setStandardHours(new BigDecimal("8"));
        Employee emp = employee();
        emp.setShift(night);
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-02 01:00:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertTrue(result.errors().isEmpty());
        assertEquals(1, result.items().size());
        assertEquals(LocalDate.of(2026, 9, 1), result.items().get(0).workDate());
        assertEquals(0, BigDecimal.ZERO.compareTo(result.items().get(0).workAmount()));
        assertEquals(1, result.singlePunchDays());
    }

    @Test
    void derive_caRiengNhanVien_duocDung() {
        WorkShift custom = defaultShift();
        custom.setWorkStart(LocalTime.of(13, 0));
        custom.setWorkEnd(LocalTime.of(21, 0));
        Employee emp = employee();
        emp.setShift(custom);
        when(employeeRepository.findByCodeAndIsDeletedFalse("NV-00001")).thenReturn(Optional.of(emp));
        var punches = List.of(
                punch(2, "NV-00001", "2026-09-01 13:00:00"),
                punch(3, "NV-00001", "2026-09-01 21:00:00"));
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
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
        var result = deriveService.derive(YearMonth.of(2026, 9), punches);
        assertEquals(2, result.errors().size());
        assertEquals(1, result.items().size());
    }
}
