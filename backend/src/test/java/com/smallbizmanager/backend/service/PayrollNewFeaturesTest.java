package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.PayrollUpdateRequest;
import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.BonusRepository;
import com.smallbizmanager.backend.repository.CostAllocationRepository;
import com.smallbizmanager.backend.repository.EmployeeAdvanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.KpiRecordRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.PayrollAdjustmentRepository;
import com.smallbizmanager.backend.repository.PayrollCustomItemRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.ProductionRecordRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.RevenueRecordRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.UserRepository;

@ExtendWith(MockitoExtension.class)
class PayrollNewFeaturesTest {

    @Mock
    PayrollRepository payrollRepository;
    @Mock
    PayrollAdjustmentRepository payrollAdjustmentRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    AttendanceRepository attendanceRepository;
    @Mock
    LeaveRequestRepository leaveRequestRepository;
    @Mock
    SalaryRuleRepository salaryRuleRepository;
    @Mock
    AttendancePeriodRepository attendancePeriodRepository;
    @Mock
    PublicHolidayRepository publicHolidayRepository;
    @Mock
    ProductionRecordRepository productionRecordRepository;
    @Mock
    RevenueRecordRepository revenueRecordRepository;
    @Mock
    EmployeeAdvanceRepository advanceRepository;
    @Mock
    BonusRepository bonusRepository;
    @Mock
    KpiRecordRepository kpiRecordRepository;
    @Mock
    PayrollCustomItemRepository customItemRepository;
    @Mock
    CostAllocationRepository costAllocationRepository;
    @Mock
    UserRepository userRepository;

    @InjectMocks
    PayrollService payrollService;

    private static SalaryRule rule(String type, String key, String value, LocalDate from) {
        SalaryRule rule = new SalaryRule();
        rule.setRuleType(type);
        rule.setRuleKey(key);
        rule.setRuleValue(new BigDecimal(value));
        rule.setUnit("TEST");
        rule.setEffectiveFrom(from);
        return rule;
    }

    private static SalaryRule rule(String type, String key, String value, LocalDate from, LocalDate to) {
        SalaryRule rule = rule(type, key, value, from);
        rule.setEffectiveTo(to);
        return rule;
    }

    private static List<SalaryRule> standardRules() {
        LocalDate y2026 = LocalDate.of(2026, 1, 1);
        LocalDate y2024 = LocalDate.of(2024, 1, 1);
        return List.of(
                rule("CALC", "WORKDAYS", "26", y2024),
                rule("OT", "OT_MULTIPLIER", "1.5", y2024),
                rule("INSURANCE", "BHXH", "8", y2024),
                rule("INSURANCE", "BHYT", "1.5", y2024),
                rule("INSURANCE", "BHTN", "1", y2024),
                rule("CALC", "INSURANCE_CAP", "46800000", y2024, LocalDate.of(2026, 6, 30)),
                rule("CALC", "INSURANCE_CAP", "50600000", LocalDate.of(2026, 7, 1)),
                rule("CALC", "MIN_WAGE_VUNG_I", "5310000", y2026),
                rule("CALC", "MIN_WAGE_VUNG_II", "4730000", y2026),
                rule("CALC", "MIN_WAGE_VUNG_III", "4140000", y2026),
                rule("CALC", "MIN_WAGE_VUNG_IV", "3700000", y2026),
                rule("ALLOWANCE", "LUNCH", "700000", y2024),
                rule("ALLOWANCE", "FUEL", "500000", y2024),
                rule("ALLOWANCE", "PHONE", "300000", y2024),
                rule("DEDUCTION", "SELF", "15500000", y2026),
                rule("DEDUCTION", "DEPENDENT", "6200000", y2026),
                rule("PIT_BRACKET", "10000000", "5", y2026),
                rule("PIT_BRACKET", "30000000", "10", y2026),
                rule("PIT_BRACKET", "60000000", "20", y2026),
                rule("PIT_BRACKET", "100000000", "30", y2026),
                rule("PIT_BRACKET", "9999999999", "35", y2026));
    }

    private static Employee employee(String base) {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-TEST-01");
        e.setFullName("Nguyen Van Test");
        e.setBaseSalary(new BigDecimal(base));
        e.setStartDate(LocalDate.of(2024, 1, 1));
        e.setContractType(ContractType.FIXED_TERM);
        e.setInsuranceNo("1234567890");
        e.setPersonalTaxCode("1234567890");
        e.setDependents(0);
        return e;
    }

    private static AttendanceRepository.MonthlyAttendanceRow attendance(String workDays, String otHours) {
        AttendanceRepository.MonthlyAttendanceRow row =
                mock(AttendanceRepository.MonthlyAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDays()).thenReturn(new BigDecimal(workDays));
        when(row.getOtHours()).thenReturn(new BigDecimal(otHours));
        return row;
    }

    private static AttendanceRepository.UnpaidAttendanceRow stoppageDay(LocalDate date) {
        AttendanceRepository.UnpaidAttendanceRow row =
                mock(AttendanceRepository.UnpaidAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDate()).thenReturn(date);
        return row;
    }

    // Tháng 9/2026: 30 ngày, 4 Chủ nhật → công chuẩn động = 26
    private void givenSeptemberStubs(Employee emp, List<AttendanceRepository.MonthlyAttendanceRow> att) {
        AttendancePeriod period = new AttendancePeriod();
        period.setFinalized(true);
        when(attendancePeriodRepository.findById(any())).thenReturn(Optional.of(period));
        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(att);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));
    }

    @Test
    void finalize_PurgesOrphanDrafts() {
        // Dòng nháp của NV đã nghỉ trước kỳ (hết 08/2026) bị xóa thay vì chốt theo;
        // dòng người đang làm được chốt bình thường
        Employee emp1 = employee("6000000");
        Employee emp2 = employee("6000000");
        emp2.setId(2L);
        emp2.setCode("NV-00002");
        emp2.setEndDate(LocalDate.of(2026, 8, 15));
        Payroll activeRow =
                new Payroll();
        activeRow.setId(1L);
        activeRow.setPeriod("2026-09");
        activeRow.setRunType(RunType.OFFICIAL);
        activeRow.setEmployee(emp1);
        activeRow.setStatus(PayrollStatus.DRAFT);
        activeRow.setNetSalary(BigDecimal.ZERO);
        activeRow.setOtherDeduction(BigDecimal.ZERO);
        Payroll orphanRow =
                new Payroll();
        orphanRow.setId(2L);
        orphanRow.setPeriod("2026-09");
        orphanRow.setRunType(RunType.OFFICIAL);
        orphanRow.setEmployee(emp2);
        orphanRow.setStatus(PayrollStatus.DRAFT);
        orphanRow.setNetSalary(BigDecimal.ZERO);
        orphanRow.setOtherDeduction(BigDecimal.ZERO);
        when(payrollRepository.findByPeriodAndRunTypeOrderById("2026-09", RunType.OFFICIAL))
                .thenReturn(new ArrayList<>(List.of(activeRow, orphanRow)));
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp1, emp2));
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());

        payrollService.finalizePeriod("2026-09");

        verify(payrollRepository).delete(orphanRow);
        var saveCap = org.mockito.ArgumentCaptor
                .forClass(java.util.List.class);
        verify(payrollRepository).saveAll(saveCap.capture());
        assertThat(saveCap.getValue()).hasSize(1);
        assertThat(activeRow.getStatus())
                .isEqualTo(PayrollStatus.APPROVED);
    }

    @Test
    void dynamicDivisor_September26_February24() {
        // Công chuẩn động theo lịch: 09/2026 (30 ngày − 4 CN) = 26; 02/2026 (28 ngày − 4 CN) = 24
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        assertThat(payrollService.loadRules(LocalDate.of(2026, 9, 30)).workdaysDivisor())
                .isEqualByComparingTo(new BigDecimal("26"));
        assertThat(payrollService.loadRules(LocalDate.of(2026, 2, 28)).workdaysDivisor())
                .isEqualByComparingTo(new BigDecimal("24"));
    }

    @Test
    void table_YearWithHolidaysNoWarning() {
        // Năm 2026 có khai báo lễ (ngoài tháng tính) → không cảnh báo thiếu lễ,
        // đồng thời lễ ngoài tháng không lọt vào công lễ nghỉ của kỳ
        Employee emp = employee("6000000");
        givenSeptemberStubs(emp, List.of(attendance("26", "0")));
        PublicHoliday h =
                new PublicHoliday();
        h.setHolidayDate(LocalDate.of(2026, 1, 1));
        h.setName("Tết Dương lịch");
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenAnswer(inv -> {
            LocalDate from = inv.getArgument(0);
            LocalDate to = inv.getArgument(1);
            return (!from.isAfter(h.getHolidayDate()) && !to.isBefore(h.getHolidayDate()))
                    ? List.of(h) : List.of();
        });

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.warnings()).noneMatch(w -> w.contains("ngày lễ"));
        assertThat(table.rows().get(0).holidayDays()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void weeklyRestDay_Configurable() {
        // Doanh nghiệp nghỉ thứ 2: công chuẩn 09/2026 = 30 − 4 thứ 2 = 26, ngày nghỉ tuần = MONDAY
        List<SalaryRule> rules = new ArrayList<>(standardRules());
        rules.add(rule("CALC", "WEEKLY_REST_DAY", "1", LocalDate.of(2024, 1, 1)));
        when(salaryRuleRepository.findAll()).thenReturn(rules);
        assertThat(payrollService.loadRules(LocalDate.of(2026, 9, 30)).weeklyRestDay())
                .isEqualTo(DayOfWeek.MONDAY);
    }

    @Test
    void calculate_Contract90Percent() {
        // Khoán 10tr × 100% = 10tr + phụ cấp 1.5tr = 11.5tr; BH trên lương HĐ 6tr = 630k
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.CONTRACT);
        emp.setPayRate(new BigDecimal("10000000"));
        givenSeptemberStubs(emp, List.of(attendance("26", "0")));

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("10000000"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("10870000"));
    }

    @Test
    void calculate_RevenueMissingTargetWarns() {
        // Có tỉ lệ hoa hồng nhưng quên chỉ tiêu: hoa hồng tính trên toàn bộ doanh số
        // → cảnh báo để HR đặt chỉ tiêu, tránh trả thừa
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.REVENUE);
        emp.setCommissionRate(new BigDecimal("5"));
        givenSeptemberStubs(emp, List.of(attendance("26", "0")));
        RevenueRecordRepository.RevenueTotalRow rev = mock(RevenueRecordRepository.RevenueTotalRow.class);
        when(rev.getEmployeeId()).thenReturn(1L);
        when(rev.getRevenueTotal()).thenReturn(new BigDecimal("150000000"));
        when(revenueRecordRepository.sumRevenueByPeriod(any(), any())).thenReturn(List.of(rev));

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("13500000"));
        assertThat(table.rows().get(0).warnings())
                .anyMatch(w -> w.contains("toàn bộ doanh số"));
    }

    @Test
    void calculate_RevenueExceedTarget() {
        // Cứng 6tr + hoa hồng (150tr − 100tr) × 5% = 2.5tr → chính 8.5tr
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.REVENUE);
        emp.setCommissionRate(new BigDecimal("5"));
        emp.setRevenueTarget(new BigDecimal("100000000"));
        givenSeptemberStubs(emp, List.of(attendance("26", "0")));
        RevenueRecordRepository.RevenueTotalRow rev = mock(RevenueRecordRepository.RevenueTotalRow.class);
        when(rev.getEmployeeId()).thenReturn(1L);
        when(rev.getRevenueTotal()).thenReturn(new BigDecimal("150000000"));
        when(revenueRecordRepository.sumRevenueByPeriod(any(), any())).thenReturn(List.of(rev));

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("8500000"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("9370000"));
    }

    @Test
    void calculate_Stoppage10Days() {
        // 20 công thường (6tr/26×20 = 4615385) + ngừng 10 ngày (6tr/26×10 = 2307692)
        Employee emp = employee("6000000");
        List<AttendanceRepository.UnpaidAttendanceRow> stops = List.of(
                stoppageDay(LocalDate.of(2026, 9, 1)), stoppageDay(LocalDate.of(2026, 9, 2)),
                stoppageDay(LocalDate.of(2026, 9, 3)), stoppageDay(LocalDate.of(2026, 9, 4)),
                stoppageDay(LocalDate.of(2026, 9, 7)), stoppageDay(LocalDate.of(2026, 9, 8)),
                stoppageDay(LocalDate.of(2026, 9, 9)), stoppageDay(LocalDate.of(2026, 9, 10)),
                stoppageDay(LocalDate.of(2026, 9, 11)), stoppageDay(LocalDate.of(2026, 9, 14)));
        givenSeptemberStubs(emp, List.of(attendance("20", "0")));
        when(attendanceRepository.findStoppageDays(any(), any())).thenReturn(stops);

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).stoppageAmount()).isEqualByComparingTo(new BigDecimal("2307692"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("7793077"));
    }

    @Test
    void settle_BonusTaxableAndAdvanceDeducted() {
        // Thưởng 2tr cộng vào tổng chịu thuế, ứng 1tr trừ thẳng thực nhận
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2026, 9, 30));
        Payroll payroll =
                new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setBaseSalary(new BigDecimal("6000000"));
        payroll.setAttendanceSalary(new BigDecimal("6000000"));
        payroll.setBonusAmount(new BigDecimal("2000000"));
        payroll.setAdvanceAmount(new BigDecimal("1000000"));
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("6000000");

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        // tổng 8tr − BH 630k − thuế 0 − ứng 1tr = 6370000
        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("6370000"));
    }

    @Test
    void settle_InsurableAllowanceAddedToInsuranceBase() {
        // Phụ cấp thâm niên 2tr phải đóng BH: căn cứ 12tr + 2tr = 14tr
        List<SalaryRule> rules = new ArrayList<>(standardRules());
        rules.add(rule("ALLOWANCE_INSURABLE", "SENIORITY", "2000000", LocalDate.of(2024, 1, 1)));
        when(salaryRuleRepository.findAll()).thenReturn(rules);
        PayrollService.Rules loaded = payrollService.loadRules(LocalDate.of(2026, 9, 30));
        Payroll payroll =
                new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setBaseSalary(new BigDecimal("12000000"));
        payroll.setAttendanceSalary(new BigDecimal("12000000"));
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("12000000");

        payrollService.settle(payroll, emp, loaded, 0, new ArrayList<>());

        // (14tr × 9.5%) + (14tr × 1%) = 1330000 + 140000 = 1470000
        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("1470000"));
    }

    @Test
    void settle_ProbationTooLongWarns() {        // Thử việc 152 ngày (OTHER tối đa 6) → cảnh báo
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2026, 9, 30));
        Payroll payroll =
                new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setBaseSalary(new BigDecimal("6000000"));
        payroll.setAttendanceSalary(new BigDecimal("6000000"));
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("6000000");
        emp.setContractType(ContractType.PROBATION);
        emp.setStartDate(LocalDate.of(2026, 1, 1));
        emp.setEndDate(LocalDate.of(2026, 6, 1));
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        assertThat(warnings).anyMatch(w -> w.contains("thử việc") && w.contains("152"));
    }

    @Test
    void paymentDueDate_FifthOfNextMonth() {
        assertThat(PayrollService.paymentDueDate("2026-09", 5)).isEqualTo(LocalDate.of(2026, 10, 5));
    }

    @Test
    void calculate_SpecialOtUses300hCap() {
        // OT lũy kế 250 giờ: thường vượt 200, đặc thù (300) thì không
        Employee emp = employee("6000000");
        givenSeptemberStubs(emp, List.of(attendance("26", "0")));
        AttendanceRepository.YearOtRow year = mock(AttendanceRepository.YearOtRow.class);
        when(year.getEmployeeId()).thenReturn(1L);
        when(year.getYearOtHours()).thenReturn(new BigDecimal("250"));
        when(attendanceRepository.sumOtYearToDate(any(), any())).thenReturn(List.of(year));

        assertThat(payrollService.calculate("2026-09").rows().get(0).warnings())
                .anyMatch(w -> w.contains("200"));

        emp.setSpecialOt(true);
        assertThat(payrollService.calculate("2026-09").rows().get(0).warnings())
                .noneMatch(w -> w.contains("giờ/năm"));
    }

    @Test
    void requirePeriodEditable_BlockedWhenFinalized() {
        // Kỳ đã chốt lương chính thức: chặn phát sinh mới, kỳ mở cho qua
        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(
                eq("2026-09"), eq(RunType.OFFICIAL), any())).thenReturn(true);
        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(
                eq("2026-10"), eq(RunType.OFFICIAL), any())).thenReturn(false);

        assertThatThrownBy(() -> payrollService.requirePeriodEditable("2026-09"))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_ALREADY_FINALIZED"));
        payrollService.requirePeriodEditable("2026-10");
    }

    @Test
    void updateRow_ManualStoppageKept() {        // Sửa tay lương ngừng việc (sàn Đ99 + phần thỏa thuận): tính lại không xóa
        Employee emp = employee("6000000");
        Payroll payroll =
                new Payroll();
        payroll.setId(9L);
        payroll.setPeriod("2026-09");
        payroll.setEmployee(emp);
        payroll.setStatus(PayrollStatus.DRAFT);
        payroll.setBaseSalary(new BigDecimal("6000000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        when(payrollRepository.findWithEmployeeById(9L)).thenReturn(Optional.of(payroll));
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        List<AttendanceRepository.MonthlyAttendanceRow> att = List.of(attendance("26", "0"));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(att);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));
        PayrollUpdateRequest req =
                new PayrollUpdateRequest(
                        null, null, null, null, null, null, null, null,
                        new BigDecimal("500000"), null, "thoa thuan cao hon san");

        var detail = payrollService.updateRow(9L, req, 1L);

        assertThat(payroll.getStoppageAmount()).isEqualByComparingTo(new BigDecimal("500000"));
        assertThat(detail.row().stoppageAmount()).isEqualByComparingTo(new BigDecimal("500000"));
    }

    @Test
    void updateRow_AdvanceNotEditable() {
        // Dòng tạm ứng không sửa tay (sửa qua /api/advances rồi tính lại lượt)
        Payroll payroll =
                new Payroll();
        payroll.setId(9L);
        payroll.setPeriod("2026-09");
        payroll.setRunType(RunType.ADVANCE);
        payroll.setEmployee(employee("6000000"));
        payroll.setStatus(PayrollStatus.DRAFT);
        when(payrollRepository.findWithEmployeeById(9L)).thenReturn(Optional.of(payroll));
        PayrollUpdateRequest req =
                new PayrollUpdateRequest(
                        null, null, null, null, null, null, null, null, null, null, "test");

        assertThatThrownBy(() -> payrollService.updateRow(9L, req, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_NOT_EDITABLE"));
    }

    @Test
    void getDetail_AdvanceNoSpuriousWarnings() {        // Chi tiết dòng tạm ứng: không cảnh báo oan kiểu "lương cơ bản chưa thiết lập"
        Employee emp = employee("6000000");
        Payroll payroll =
                new Payroll();
        payroll.setId(9L);
        payroll.setPeriod("2026-09");
        payroll.setRunType(RunType.ADVANCE);
        payroll.setEmployee(emp);
        payroll.setStatus(PayrollStatus.DRAFT);
        payroll.setAdvanceAmount(new BigDecimal("2000000"));
        payroll.setNetSalary(new BigDecimal("2000000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        when(payrollRepository.findWithEmployeeById(9L)).thenReturn(Optional.of(payroll));
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        List<AttendanceRepository.MonthlyAttendanceRow> att = List.of(attendance("26", "0"));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(att);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());

        var detail = payrollService.getDetail(9L);

        assertThat(detail.row().warnings()).isEmpty();
        assertThat(detail.row().taxableIncome()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void payslip_AdvanceNoLateInterest() {
        // Phiếu tạm ứng không có kỳ hạn/lãi chậm trả (dù kỳ đã qua hạn trả lương chính)
        Employee emp = employee("6000000");
        Payroll payroll =
                new Payroll();
        payroll.setId(9L);
        payroll.setPeriod("2026-09");
        payroll.setRunType(RunType.ADVANCE);
        payroll.setEmployee(emp);
        payroll.setStatus(PayrollStatus.DRAFT);
        payroll.setAdvanceAmount(new BigDecimal("2000000"));
        payroll.setNetSalary(new BigDecimal("2000000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        when(payrollRepository.findWithEmployeeById(9L)).thenReturn(Optional.of(payroll));
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        List<AttendanceRepository.MonthlyAttendanceRow> att = List.of(attendance("26", "0"));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(att);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());

        var slip = payrollService.payslip(9L);

        assertThat(slip.lateDays()).isEqualTo(0);
        assertThat(slip.lateInterest()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void updateRow_InvalidCompletionRejected() {
        // % khoán 120 vượt 0–100 → chặn (giữ nguyên công thức, chỉ kiểm tra validation)
        Payroll payroll =
                new Payroll();
        payroll.setId(9L);
        payroll.setPeriod("2026-09");
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.CONTRACT);
        emp.setPayRate(new BigDecimal("10000000"));
        payroll.setEmployee(emp);
        payroll.setStatus(PayrollStatus.DRAFT);
        when(payrollRepository.findWithEmployeeById(9L)).thenReturn(Optional.of(payroll));
        PayrollUpdateRequest req =
                new PayrollUpdateRequest(
                        null, null, null, null, null, null, null, null,
                        new BigDecimal("100"), new BigDecimal("120"), "test");

        assertThatThrownBy(() -> payrollService.updateRow(9L, req, 1L))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("INVALID_COMPLETION"));
    }

    @Test
    void settle_PersonalInsurableAllowanceAddedToBase() {
        // Phụ cấp thâm niên riêng 1tr: căn cứ 6tr + 1tr = 7tr → BH = 7tr × 10,5% = 735k
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2026, 9, 30));
        Payroll payroll =
                new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setBaseSalary(new BigDecimal("6000000"));
        payroll.setAttendanceSalary(new BigDecimal("6000000"));
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("6000000");
        emp.setInsurableAllowance(new BigDecimal("1000000"));

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("735000"));
        // BHTN đã đóng trong kỳ được ghi nhận để tra lịch sử trợ cấp
        assertThat(payroll.getBhtnAmount()).isEqualByComparingTo(new BigDecimal("70000"));
    }
}
