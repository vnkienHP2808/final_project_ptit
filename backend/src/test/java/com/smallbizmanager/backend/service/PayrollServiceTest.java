package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.config.PayrollProperties;
import com.smallbizmanager.backend.dto.request.PayrollUpdateRequest;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.dto.response.PayrollRowResponse;
import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.Attendance;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.AttendanceStatus;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.enums.SalaryRuleKey;
import com.smallbizmanager.backend.enums.SalaryRuleType;
import com.smallbizmanager.backend.enums.SalaryRuleUnit;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;

@ExtendWith(MockitoExtension.class)
class PayrollServiceTest {

    static final String PERIOD = "2026-09";
    // tháng 9/2026 nghỉ Chủ nhật (6, 13, 20, 27); công ty mặc định nghỉ Chủ nhật
    static final Set<DayOfWeek> SUNDAY_ONLY = Set.of(DayOfWeek.SUNDAY);
    static final List<PayrollStatus> LOCKED = List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);

    @Mock
    PayrollRepository payrollRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    AttendanceCalendarService attendanceCalendarService;
    @Mock
    SalaryRuleRepository salaryRuleRepository;
    @Mock
    TaxPolicyService taxPolicyService;

    SalaryRuleService salaryRuleService;
    PayrollService payrollService;

    @BeforeEach
    void setUp() {
        salaryRuleService = new SalaryRuleService(salaryRuleRepository);
        payrollService = new PayrollService(payrollRepository, employeeRepository,
                attendanceRepository, attendanceCalendarService, testProperties(Region.I),
                salaryRuleService, taxPolicyService);
    }

    // dựng lại service theo vùng khác (trần BHTN khác) mà không cần mock thêm
    private PayrollService serviceWith(Region region) {
        return new PayrollService(payrollRepository, employeeRepository,
                attendanceRepository, attendanceCalendarService, testProperties(region),
                salaryRuleService, taxPolicyService);
    }

    // giữ đúng bộ tham số đang cấu hình trong application.yaml để test số liệu nghiệp vụ
    private PayrollProperties testProperties(Region region) {
        PayrollProperties properties = new PayrollProperties();
        properties.setRegion(region);
        properties.setMinimumWages(Map.of(
                "I", new BigDecimal("5310000"),
                "II", new BigDecimal("4730000"),
                "III", new BigDecimal("4140000"),
                "IV", new BigDecimal("3700000")));

        PayrollProperties.Insurance insurance = new PayrollProperties.Insurance();
        insurance.setBhxhBhytRate(new BigDecimal("0.095"));
        insurance.setBhtnRate(new BigDecimal("0.01"));
        insurance.setFloor(new BigDecimal("2530000"));
        insurance.setBhxhBhytCap(new BigDecimal("50600000"));
        insurance.setBhtnCapMultiplier(new BigDecimal("20"));
        insurance.setUnpaidDaysNoInsurance(14);
        properties.setInsurance(insurance);

        PayrollProperties.Tax tax = new PayrollProperties.Tax();
        tax.setSelfDeduction(new BigDecimal("15500000"));
        tax.setDependentDeduction(new BigDecimal("6200000"));
        tax.setProbationThreshold(new BigDecimal("5000000"));
        tax.setProbationRate(new BigDecimal("0.10"));
        tax.setMaxOtherDeductionRate(new BigDecimal("0.30"));
        tax.setBrackets(List.of(
                bracket(10_000_000L, "0.05"),
                bracket(30_000_000L, "0.10"),
                bracket(60_000_000L, "0.20"),
                bracket(100_000_000L, "0.30"),
                bracket(null, "0.35")));
        properties.setTax(tax);

        PayrollProperties.Overtime overtime = new PayrollProperties.Overtime();
        overtime.setNormalRate(new BigDecimal("1.5"));
        overtime.setWeeklyRestRate(new BigDecimal("2"));
        overtime.setHolidayRate(new BigDecimal("3"));
        properties.setOvertime(overtime);

        PayrollProperties.Work work = new PayrollProperties.Work();
        work.setHoursPerDay(new BigDecimal("8"));
        properties.setWork(work);

        return properties;
    }

    private PayrollProperties.TaxBracket bracket(Long upTo, String rate) {
        PayrollProperties.TaxBracket bracket = new PayrollProperties.TaxBracket();
        bracket.setUpTo(upTo);
        bracket.setRate(new BigDecimal(rate));
        return bracket;
    }

    private Employee employee(String code, String base, ContractType type, int dependents) {
        Employee e = new Employee();
        e.setId((long) code.hashCode());
        e.setCode(code);
        e.setFullName("NV " + code);
        e.setBaseSalary(new BigDecimal(base));
        e.setContractType(type);
        e.setDependentsCount(dependents);
        return e;
    }

    private Attendance attendance(Employee emp, LocalDate date, BigDecimal work,
            BigDecimal ot, AttendanceStatus status) {
        Attendance a = new Attendance();
        a.setEmployee(emp);
        a.setWorkDate(date);
        a.setWorkAmount(work);
        a.setOtHours(ot);
        a.setStatus(status);
        return a;
    }

    // n ngày PRESENT đầu tiên của tháng 9/2026, bỏ qua Chủ nhật (nghỉ hằng tuần)
    private List<Attendance> presentDays(Employee emp, int n) {
        List<Attendance> list = new ArrayList<>();
        int day = 1;
        while (list.size() < n && day <= 30) {
            LocalDate date = LocalDate.of(2026, 9, day++);
            if (date.getDayOfWeek() == DayOfWeek.SUNDAY) {
                continue;
            }
            list.add(attendance(emp, date, BigDecimal.ONE, BigDecimal.ZERO, AttendanceStatus.PRESENT));
        }
        return list;
    }

    private void mockCalendar(int standardDays, List<AttendanceHolidayResponse> holidays) {
        when(attendanceCalendarService.monthCalendar(YearMonth.of(2026, 9)))
                .thenReturn(new AttendanceCalendarService.MonthCalendar(standardDays, SUNDAY_ONLY, holidays));
    }

    // stub đủ cho luồng calculate + buildTable; existing = dòng lương đã có từ lần tính trước
    private void mockCalculate(Employee emp, int standardDays, List<Attendance> records,
            List<AttendanceHolidayResponse> holidays, Optional<Payroll> existing) {
        mockCalendar(standardDays, holidays);
        when(employeeRepository.findByIsDeletedFalseOrderByCodeAsc()).thenReturn(List.of(emp));
        when(attendanceRepository.findByWorkDateBetween(any(), any())).thenReturn(records);
        when(payrollRepository.existsByPeriodAndStatusIn(PERIOD, LOCKED)).thenReturn(false);
        when(payrollRepository.findByEmployeeIdAndPeriod(emp.getId(), PERIOD)).thenReturn(existing);
        when(payrollRepository.save(any(Payroll.class))).thenAnswer(i -> i.getArgument(0));
        when(payrollRepository.findByPeriodOrderByIdAsc(PERIOD))
                .thenReturn(existing.map(List::of).orElseGet(List::of));
    }

    private Payroll savedRow() {
        ArgumentCaptor<Payroll> captor = ArgumentCaptor.forClass(Payroll.class);
        verify(payrollRepository).save(captor.capture());
        return captor.getValue();
    }

    private Payroll draftFor(Employee emp) {
        Payroll row = new Payroll();
        row.setEmployee(emp);
        row.setPeriod(PERIOD);
        row.setStatus(PayrollStatus.DRAFT);
        return row;
    }

    // ==================== Tính lương cơ bản ====================

    @Test
    void viDuTaiLieu_tinhDungNet() {
        // mục 10 tài liệu: base 20tr, chuẩn 26, thực tế 24 công, phụ cấp 1tr + thưởng 0.5tr, 1 người phụ thuộc
        Employee emp = employee("NV-001", "20000000", ContractType.INDEFINITE, 1);
        Payroll draft = draftFor(emp);
        draft.setAllowance(new BigDecimal("1000000"));
        draft.setBonus(new BigDecimal("500000"));
        mockCalculate(emp, 26, presentDays(emp, 24), List.of(), Optional.of(draft));
        PayrollTableResponse table = payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        assertEquals(0, new BigDecimal("18461538").compareTo(row.getAttendanceSalary()));
        assertEquals(0, BigDecimal.ZERO.compareTo(row.getOtAmount()));
        assertEquals(0, new BigDecimal("19961538").compareTo(row.getTotalIncome()));
        assertEquals(0, new BigDecimal("2100000").compareTo(row.getInsuranceDeduction()));
        assertEquals(0, BigDecimal.ZERO.compareTo(row.getTaxableIncome()));
        assertEquals(0, BigDecimal.ZERO.compareTo(row.getPitAmount()));
        assertEquals(0, new BigDecimal("17861538").compareTo(row.getNetSalary()));
        assertEquals(PayrollStatus.DRAFT, row.getStatus());
        // Trả thêm dữ liệu giảm trừ gia cảnh để màn chi tiết giải trình được cách tính thuế.
        PayrollRowResponse response = table.rows().get(0);
        assertEquals(0, new BigDecimal("15500000").compareTo(response.selfDeduction()));
        assertEquals(0, new BigDecimal("6200000").compareTo(response.dependentDeduction()));
        assertEquals(1, response.dependentsCount());
        assertFalse(response.probation());
    }

    @Test
    void thueLuyTien_5Bac_dung() {
        // Đ.9 Luật TNCN 109/2025/QH15 (195 bậc 5/10/20/30/35):
        // 35tr -> 10trx5% + 20trx10% + 5trx20% = 3,5tr; 60tr -> 8,5tr
        assertEquals(0, new BigDecimal("3500000")
                .compareTo(payrollService.progressiveTax(new BigDecimal("35000000"))));
        assertEquals(0, new BigDecimal("8500000")
                .compareTo(payrollService.progressiveTax(new BigDecimal("60000000"))));
        assertEquals(0, BigDecimal.ZERO
                .compareTo(payrollService.progressiveTax(BigDecimal.ZERO)));
    }

    @Test
    void bieuThueTrongDb_duocUuTienHonYaml() {
        // Cùng thu nhập tính thuế 35tr, biểu thuế DB chỉ có 2 bậc 10%/20%:
        // 10tr x 10% + 25tr x 20% = 6tr (khác biểu YAML 5 bậc = 3,5tr).
        List<TaxPolicySnapshot.Bracket> brackets = List.of(
                new TaxPolicySnapshot.Bracket(1, BigDecimal.ZERO,
                        new BigDecimal("10000000"), new BigDecimal("0.10")),
                new TaxPolicySnapshot.Bracket(2, new BigDecimal("10000000"),
                        null, new BigDecimal("0.20")));
        assertEquals(0, new BigDecimal("6000000")
                .compareTo(payrollService.progressiveTax(new BigDecimal("35000000"), brackets)));
    }

    @Test
    void bieuThueCu_7Bac_truocThang7_2026() {
        // Biểu thuế trước 01/07/2026: 7 bậc, mốc 5/10/18/32/52/80tr.
        // 35tr -> 5trx5% + 5trx10% + 8trx15% + 3trx20% = 5,5tr
        List<TaxPolicySnapshot.Bracket> brackets = List.of(
                new TaxPolicySnapshot.Bracket(1, BigDecimal.ZERO,
                        new BigDecimal("5000000"), new BigDecimal("0.05")),
                new TaxPolicySnapshot.Bracket(2, new BigDecimal("5000000"),
                        new BigDecimal("10000000"), new BigDecimal("0.10")),
                new TaxPolicySnapshot.Bracket(3, new BigDecimal("10000000"),
                        new BigDecimal("18000000"), new BigDecimal("0.15")),
                new TaxPolicySnapshot.Bracket(4, new BigDecimal("18000000"),
                        new BigDecimal("32000000"), new BigDecimal("0.20")),
                new TaxPolicySnapshot.Bracket(5, new BigDecimal("32000000"),
                        new BigDecimal("52000000"), new BigDecimal("0.25")),
                new TaxPolicySnapshot.Bracket(6, new BigDecimal("52000000"),
                        new BigDecimal("80000000"), new BigDecimal("0.30")),
                new TaxPolicySnapshot.Bracket(7, new BigDecimal("80000000"),
                        null, new BigDecimal("0.35")));
        assertEquals(0, new BigDecimal("5500000")
                .compareTo(payrollService.progressiveTax(new BigDecimal("35000000"), brackets)));
    }

    @Test
    void bieuThueDb_duocDungKhiTinhLuong() {
        Employee emp = employee("NV-TAX-DB", "20000000", ContractType.INDEFINITE, 0);
        TaxPolicySnapshot policy = new TaxPolicySnapshot(1L, "Biểu thuế test",
                LocalDate.of(2026, 7, 1), null,
                List.of(
                        new TaxPolicySnapshot.Bracket(1, BigDecimal.ZERO,
                                new BigDecimal("10000000"), new BigDecimal("0.10")),
                        new TaxPolicySnapshot.Bracket(2, new BigDecimal("10000000"),
                                null, new BigDecimal("0.20"))));
        when(taxPolicyService.snapshot(any())).thenReturn(Optional.of(policy));
        mockCalculate(emp, 26, presentDays(emp, 26), List.of(), Optional.empty());
        payrollService.calculate(PERIOD);

        Payroll row = savedRow();
        // 20tr - BH 2,1tr - giảm trừ 15,5tr = 2,4tr -> bậc 10% = 240k
        assertEquals(0, new BigDecimal("2400000").compareTo(row.getTaxableIncome()));
        assertEquals(0, new BigDecimal("240000").compareTo(row.getPitAmount()));
    }

    @Test
    void thuViec_tren5tr_khauTru10_khongDongBH() {
        Employee emp = employee("NV-TV", "10000000", ContractType.PROBATION, 0);
        mockCalculate(emp, 26, presentDays(emp, 26), List.of(), Optional.empty());
        payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        assertEquals(0, BigDecimal.ZERO.compareTo(row.getInsuranceDeduction()));
        assertEquals(0, new BigDecimal("1000000").compareTo(row.getPitAmount()));
        assertEquals(0, new BigDecimal("9000000").compareTo(row.getNetSalary()));
    }

    @Test
    void nghiNhieuHon14Ngay_khongDongBH() {
        Employee emp = employee("NV-NG", "10000000", ContractType.INDEFINITE, 0);
        mockCalculate(emp, 26, presentDays(emp, 10), List.of(), Optional.empty());
        payrollService.calculate(PERIOD);
        assertEquals(0, BigDecimal.ZERO.compareTo(savedRow().getInsuranceDeduction()));
    }

    @Test
    void luongCao_tranBHXHBHYT_50tr6() {
        Employee emp = employee("NV-CAO", "100000000", ContractType.INDEFINITE, 0);
        mockCalculate(emp, 26, presentDays(emp, 26), List.of(), Optional.empty());
        payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        // lương đóng BH 100tr: BHXH+BHYT trần 50,6tr, BHTN trần riêng vùng I 106,2tr
        // -> 50,6tr x 9,5% + 100tr x 1% = 5.807.000
        assertEquals(0, new BigDecimal("50600000").compareTo(row.getInsuranceBase()));
        assertEquals(0, new BigDecimal("5807000").compareTo(row.getInsuranceDeduction()));
    }

    @Test
    void luongSieuCao_tranBHTN_vungI_106tr2() {
        Employee emp = employee("NV-SCAO", "150000000", ContractType.INDEFINITE, 0);
        mockCalculate(emp, 26, presentDays(emp, 26), List.of(), Optional.empty());
        payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        // BHTN chạm trần 20 lần LTTV vùng I = 106,2tr
        // -> 50,6tr x 9,5% + 106,2tr x 1% = 5.869.000
        assertEquals(0, new BigDecimal("50600000").compareTo(row.getInsuranceBase()));
        assertEquals(0, new BigDecimal("5869000").compareTo(row.getInsuranceDeduction()));
    }

    @Test
    void tranBHTN_theoVungII_94tr6() {
        Employee emp = employee("NV-V2", "150000000", ContractType.INDEFINITE, 0);
        mockCalculate(emp, 26, presentDays(emp, 26), List.of(), Optional.empty());
        serviceWith(Region.II).calculate(PERIOD);
        Payroll row = savedRow();
        // vùng II: trần BHTN = 20 x 4,73tr = 94,6tr -> 50,6tr x 9,5% + 94,6tr x 1% = 5.753.000
        assertEquals(0, new BigDecimal("5753000").compareTo(row.getInsuranceDeduction()));
    }

    @Test
    void tranBHTN_theoVungIV_74tr() {
        Employee emp = employee("NV-V4", "150000000", ContractType.INDEFINITE, 0);
        mockCalculate(emp, 26, presentDays(emp, 26), List.of(), Optional.empty());
        serviceWith(Region.IV).calculate(PERIOD);
        // vùng IV: trần BHTN = 20 x 3,7tr = 74tr -> 50,6tr x 9,5% + 74tr x 1% = 5.547.000
        assertEquals(0, new BigDecimal("5547000").compareTo(savedRow().getInsuranceDeduction()));
    }

    // ==================== Tiền làm thêm ban ngày (Đ.98 BLLĐ 2019) ====================

    @Test
    void otNgayThuong_150phanTram_mienThueTNCN() {
        // 2,5 giờ làm thêm ngày thường: lương giờ = 20tr / (26 x 8) = 96.153,8462
        // -> 2,5 x 96.153,8462 x 150% = 360.577
        Employee emp = employee("NV-OT", "20000000", ContractType.INDEFINITE, 0);
        Payroll draft = draftFor(emp);
        List<Attendance> records = presentDays(emp, 24);
        records.get(9).setOtHours(new BigDecimal("2.5"));
        mockCalculate(emp, 26, records, List.of(), Optional.of(draft));
        PayrollTableResponse table = payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        assertEquals(0, new BigDecimal("2.5").compareTo(row.getOtHours()));
        assertEquals(0, new BigDecimal("360577").compareTo(row.getOtAmount()));
        assertEquals(0, new BigDecimal("18822115").compareTo(row.getTotalIncome()));
        // Đ.26 NĐ 253/2026: miễn thuế toàn bộ tiền làm thêm trả đúng mức luật:
        // TN tính thuế = 18.461.538 - 2.100.000 (BH) - 15.500.000 = 861.538 -> thuế 5% = 43.077
        assertEquals(0, new BigDecimal("861538").compareTo(row.getTaxableIncome()));
        assertEquals(0, new BigDecimal("43077").compareTo(row.getPitAmount()));
        assertEquals(0, new BigDecimal("16679038").compareTo(row.getNetSalary()));
        // ghi chú: đã tính OT ban ngày, miễn thuế, không nhập vào ô thưởng, OT đêm ngoài phạm vi
        assertEquals(1, table.notes().size());
        String note = table.notes().get(0);
        assertTrue(note.contains("2.5 giờ làm thêm"));
        assertTrue(note.contains("được miễn thuế TNCN"));
        assertTrue(note.contains("ô thưởng"));
        assertTrue(note.contains("ban đêm"));
    }

    @Test
    void quyTacLuongTrongDb_uuTienHonCauHinh() {
        // salary_rules ghi đè hệ số OT ngày thường 1.5 -> 2.0
        SalaryRule rule = new SalaryRule();
        rule.setRuleType(SalaryRuleType.OVERTIME);
        rule.setRuleKey(SalaryRuleKey.OVERTIME_NORMAL_RATE);
        rule.setRuleValue(new BigDecimal("2.0"));
        rule.setUnit(SalaryRuleUnit.MULTIPLIER);
        rule.setEffectiveFrom(LocalDate.of(2026, 1, 1));
        when(salaryRuleRepository.findEffectiveAt(any())).thenReturn(List.of(rule));

        Employee emp = employee("NV-RULE", "20000000", ContractType.INDEFINITE, 0);
        List<Attendance> records = presentDays(emp, 24);
        records.get(9).setOtHours(new BigDecimal("2.5"));
        mockCalculate(emp, 26, records, List.of(), Optional.empty());
        payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        // 2,5 x 96.153,8462 x 200% = 480.769 (thay vì 360.577 của mặc định 150%)
        assertEquals(0, new BigDecimal("480769").compareTo(row.getOtAmount()));
    }

    @Test
    void otNgayNghiHangTuan_200phanTram_khongCongVaoNgayCong() {
        // NV làm Chủ nhật 6/9: 1 công nhập vào ngày nghỉ hằng tuần = 8 giờ tăng ca x200%
        Employee emp = employee("NV-T7", "20000000", ContractType.INDEFINITE, 0);
        List<Attendance> records = presentDays(emp, 22);
        records.add(attendance(emp, LocalDate.of(2026, 9, 6), BigDecimal.ONE, BigDecimal.ZERO,
                AttendanceStatus.PRESENT));
        mockCalculate(emp, 26, records, List.of(), Optional.empty());
        payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        // ngày nghỉ hằng tuần không cộng vào ngày công: 22 công; 8 giờ OT x200% = 1.538.462
        assertEquals(0, new BigDecimal("22").compareTo(row.getWorkDays()));
        assertEquals(0, new BigDecimal("8").compareTo(row.getOtHours()));
        assertEquals(0, new BigDecimal("1538462").compareTo(row.getOtAmount()));
        assertEquals(0, new BigDecimal("16923077").compareTo(row.getAttendanceSalary()));
    }

    @Test
    void otNgayLe_300phanTram() {
        // Quốc khánh 2/9: 1 công lễ hưởng nguyên lương (Đ.112) + 2 giờ làm thêm x300%
        Employee emp = employee("NV-LE", "20000000", ContractType.INDEFINITE, 0);
        List<Attendance> records = presentDays(emp, 22);
        for (Attendance a : records) {
            if (a.getWorkDate().equals(LocalDate.of(2026, 9, 2))) {
                a.setStatus(AttendanceStatus.HOLIDAY);
                a.setOtHours(new BigDecimal("2"));
            }
        }
        mockCalculate(emp, 26, records,
                List.of(new AttendanceHolidayResponse(LocalDate.of(2026, 9, 2), "Quốc khánh")),
                Optional.empty());
        payrollService.calculate(PERIOD);
        Payroll row = savedRow();
        assertEquals(0, new BigDecimal("22").compareTo(row.getWorkDays()));
        assertEquals(0, new BigDecimal("2").compareTo(row.getOtHours()));
        // 2 x 96.153,8462 x 300% = 576.923
        assertEquals(0, new BigDecimal("576923").compareTo(row.getOtAmount()));
    }

    // ==================== Sửa tay & chốt sổ ====================

    @Test
    void suaTay_vuot30phanTram_baoLoi() {
        Payroll row = new Payroll();
        Employee emp = employee("NV-001", "20000000", ContractType.INDEFINITE, 1);
        row.setEmployee(emp);
        row.setPeriod(PERIOD);
        row.setStatus(PayrollStatus.DRAFT);
        row.setStandardDays(26);
        row.setWorkDays(new BigDecimal("24"));
        row.setAttendanceSalary(new BigDecimal("18461538"));
        row.setAllowance(BigDecimal.ZERO);
        row.setBonus(BigDecimal.ZERO);
        row.setOtherDeduction(BigDecimal.ZERO);
        when(payrollRepository.findById(1L)).thenReturn(Optional.of(row));
        // sau BH + thuế còn ~16,36tr -> khấu trừ tối đa ~4,9tr; nhập 10tr phải lỗi
        AppException e = assertThrows(AppException.class, () -> payrollService.updateRow(1L,
                new PayrollUpdateRequest(BigDecimal.ZERO, BigDecimal.ZERO, new BigDecimal("10000000"))));
        assertEquals("DEDUCTION_OVER_LIMIT", e.getCode());
        assertEquals(HttpStatus.BAD_REQUEST, e.getStatus());
    }

    @Test
    void tinhThangTuongLai_baoLoi() {
        String future = YearMonth.now().plusMonths(1).toString();
        AppException e = assertThrows(AppException.class, () -> payrollService.calculate(future));
        assertEquals("FUTURE_PERIOD", e.getCode());
    }

    @Test
    void thangDaChot_khongTinhLai() {
        when(payrollRepository.existsByPeriodAndStatusIn(PERIOD, LOCKED)).thenReturn(true);
        AppException e = assertThrows(AppException.class, () -> payrollService.calculate(PERIOD));
        assertEquals("PAYROLL_LOCKED", e.getCode());
        assertEquals(HttpStatus.CONFLICT, e.getStatus());
    }

    @Test
    void duyet_vaChi_dungLuong() {
        Employee emp = employee("NV-001", "20000000", ContractType.INDEFINITE, 0);
        Payroll row = draftFor(emp);
        row.setId(1L);
        row.setNetSalary(BigDecimal.ZERO);
        mockCalendar(26, List.of());
        when(payrollRepository.findByPeriodOrderByIdAsc(PERIOD)).thenReturn(List.of(row));
        when(payrollRepository.existsByPeriodAndStatusIn(PERIOD, LOCKED)).thenReturn(false);
        payrollService.approve(PERIOD);
        assertEquals(PayrollStatus.APPROVED, row.getStatus());
        payrollService.markPaid(PERIOD);
        assertEquals(PayrollStatus.PAID, row.getStatus());
        assertNotNull(row.getPaidAt());
    }

    @Test
    void chiKhiChuaDuyet_baoLoi() {
        when(payrollRepository.findByPeriodOrderByIdAsc(PERIOD)).thenReturn(List.of());
        AppException e = assertThrows(AppException.class, () -> payrollService.markPaid(PERIOD));
        assertEquals("PAYROLL_NOT_APPROVED", e.getCode());
    }
}
