package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.PublicHoliday;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.enums.Region;
import com.smallbizmanager.backend.exception.AppException;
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
import com.smallbizmanager.backend.repository.AttendancePeriodRepository;
import com.smallbizmanager.backend.repository.ProductionRecordRepository;
import com.smallbizmanager.backend.repository.PublicHolidayRepository;
import com.smallbizmanager.backend.repository.RevenueRecordRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.UserRepository;

@ExtendWith(MockitoExtension.class)
class PayrollServiceTest {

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

    private static SalaryRule rule(String type, String key, String value) {
        return rule(type, key, value, LocalDate.of(2024, 1, 1), null);
    }

    private static SalaryRule rule(String type, String key, String value, LocalDate from, LocalDate to) {
        SalaryRule rule = new SalaryRule();
        rule.setRuleType(type);
        rule.setRuleKey(key);
        rule.setRuleValue(new BigDecimal(value));
        rule.setUnit("TEST");
        rule.setEffectiveFrom(from);
        rule.setEffectiveTo(to);
        return rule;
    }

    // Bộ rule hiệu lực năm 2026 (sau migration luật mới trong db/init.sql)
    private static List<SalaryRule> standardRules() {
        return List.of(
                rule("CALC", "WORKDAYS", "26"),
                rule("OT", "OT_MULTIPLIER", "1.5"),
                rule("INSURANCE", "BHXH", "8"),
                rule("INSURANCE", "BHYT", "1.5"),
                rule("INSURANCE", "BHTN", "1"),
                rule("CALC", "INSURANCE_CAP", "50600000", LocalDate.of(2026, 7, 1), null),
                rule("CALC", "MIN_WAGE_VUNG_I", "5310000", LocalDate.of(2026, 1, 1), null),
                rule("CALC", "MIN_WAGE_VUNG_II", "4730000", LocalDate.of(2026, 1, 1), null),
                rule("CALC", "MIN_WAGE_VUNG_III", "4140000", LocalDate.of(2026, 1, 1), null),
                rule("CALC", "MIN_WAGE_VUNG_IV", "3700000", LocalDate.of(2026, 1, 1), null),
                rule("ALLOWANCE", "LUNCH", "700000"),
                rule("ALLOWANCE", "FUEL", "500000"),
                rule("ALLOWANCE", "PHONE", "300000"),
                rule("DEDUCTION", "SELF", "15500000", LocalDate.of(2026, 1, 1), null),
                rule("DEDUCTION", "DEPENDENT", "6200000", LocalDate.of(2026, 1, 1), null),
                rule("PIT_BRACKET", "10000000", "5", LocalDate.of(2026, 1, 1), null),
                rule("PIT_BRACKET", "30000000", "10", LocalDate.of(2026, 1, 1), null),
                rule("PIT_BRACKET", "60000000", "20", LocalDate.of(2026, 1, 1), null),
                rule("PIT_BRACKET", "100000000", "30", LocalDate.of(2026, 1, 1), null),
                rule("PIT_BRACKET", "9999999999", "35", LocalDate.of(2026, 1, 1), null));
    }

    // Bộ rule cũ 2024 (trước migration) để test tra cứu theo kỳ
    private static List<SalaryRule> oldRules2024() {
        return List.of(
                rule("CALC", "WORKDAYS", "26"),
                rule("OT", "OT_MULTIPLIER", "1.5"),
                rule("INSURANCE", "BHXH", "8"),
                rule("INSURANCE", "BHYT", "1.5"),
                rule("INSURANCE", "BHTN", "1"),
                rule("CALC", "INSURANCE_CAP", "46800000"),
                rule("CALC", "MIN_WAGE_VUNG_I", "4960000"),
                rule("CALC", "MIN_WAGE_VUNG_II", "4410000"),
                rule("CALC", "MIN_WAGE_VUNG_III", "3860000"),
                rule("CALC", "MIN_WAGE_VUNG_IV", "3450000"),
                rule("DEDUCTION", "SELF", "11000000"),
                rule("DEDUCTION", "DEPENDENT", "4400000"),
                rule("PIT_BRACKET", "5000000", "5"),
                rule("PIT_BRACKET", "10000000", "10"),
                rule("PIT_BRACKET", "18000000", "15"),
                rule("PIT_BRACKET", "32000000", "20"),
                rule("PIT_BRACKET", "52000000", "25"),
                rule("PIT_BRACKET", "80000000", "30"),
                rule("PIT_BRACKET", "9999999999", "35"));
    }

    private static Employee employee(String base, int dependents) {
        Employee employee = new Employee();
        employee.setId(1L);
        employee.setCode("NV-TEST-01");
        employee.setFullName("Nguyen Van Test");
        employee.setBaseSalary(new BigDecimal(base));
        employee.setStartDate(LocalDate.of(2024, 1, 1));
        employee.setContractType(ContractType.FIXED_TERM);
        employee.setInsuranceNo("1234567890");
        employee.setPersonalTaxCode("1234567890");
        employee.setDependents(dependents);
        return employee;
    }

    private static AttendanceRepository.MonthlyAttendanceRow attendance(String workDays, String otHours) {
        AttendanceRepository.MonthlyAttendanceRow row =
                mock(AttendanceRepository.MonthlyAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDays()).thenReturn(new BigDecimal(workDays));
        when(row.getOtHours()).thenReturn(new BigDecimal(otHours));
        return row;
    }

    private static AttendanceRepository.MonthlyAttendanceRow attendanceHoliday(String holidayDays, String holidayOtHours) {
        AttendanceRepository.MonthlyAttendanceRow row =
                mock(AttendanceRepository.MonthlyAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDays()).thenReturn(BigDecimal.ZERO);
        when(row.getOtHours()).thenReturn(BigDecimal.ZERO);
        when(row.getHolidayDays()).thenReturn(new BigDecimal(holidayDays));
        when(row.getHolidayOtHours()).thenReturn(new BigDecimal(holidayOtHours));
        return row;
    }

    private static PublicHoliday holiday(LocalDate date, String name) {
        PublicHoliday holiday = new PublicHoliday();
        holiday.setHolidayDate(date);
        holiday.setName(name);
        return holiday;
    }

    private static LeaveRequest unpaidLeave(
            Employee employee, LocalDate from, LocalDate to) {
        return leaveOf(employee, LeaveType.UNPAID, from, to);
    }

    private static LeaveRequest leaveOf(
            Employee employee, LeaveType type,
            LocalDate from, LocalDate to) {
        LeaveRequest leave =
                new LeaveRequest();
        leave.setEmployee(employee);
        leave.setLeaveType(type);
        leave.setStatus(LeaveStatus.APPROVED);
        leave.setStartDate(from);
        leave.setEndDate(to);
        return leave;
    }

    private static AttendanceRepository.HolidayWorkRow holidayWork(Long employeeId, LocalDate date) {
        AttendanceRepository.HolidayWorkRow row = mock(AttendanceRepository.HolidayWorkRow.class);
        when(row.getEmployeeId()).thenReturn(employeeId);
        when(row.getWorkDate()).thenReturn(date);
        return row;
    }

    private static AttendanceRepository.WeekendRow weekend(String days, String otHours) {
        AttendanceRepository.WeekendRow row = mock(AttendanceRepository.WeekendRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWeekendDays()).thenReturn(new BigDecimal(days));
        when(row.getWeekendOtHours()).thenReturn(new BigDecimal(otHours));
        return row;
    }

    private static AttendanceRepository.MonthlyAttendanceRow attendanceTotal(
            String workDays, String otHours, String holidayDays, String holidayOtHours) {
        AttendanceRepository.MonthlyAttendanceRow row =
                mock(AttendanceRepository.MonthlyAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDays()).thenReturn(new BigDecimal(workDays));
        when(row.getOtHours()).thenReturn(new BigDecimal(otHours));
        when(row.getHolidayDays()).thenReturn(new BigDecimal(holidayDays));
        when(row.getHolidayOtHours()).thenReturn(new BigDecimal(holidayOtHours));
        return row;
    }

    private static LocalDate firstWeekday(YearMonth month, int fromDay) {
        LocalDate date = month.atDay(fromDay);
        while (date.getDayOfWeek() == DayOfWeek.SUNDAY) {
            date = date.plusDays(1);
        }
        return date;
    }

    private void givenAttendanceFinalized() {
        AttendancePeriod period = new AttendancePeriod();
        period.setFinalized(true);
        when(attendancePeriodRepository.findById(any())).thenReturn(Optional.of(period));
    }

    @Test
    void calculate_FullHappyPath() {
        // Lương 12M, đủ 26 công, OT 4h, 1 người phụ thuộc:
        // chính 12M + OT 346154 + phụ cấp 1.5M = 13846154;
        // bảo hiểm 10.5% = 1260000; chịu thuế = 13846154-1260000-21700000 < 0 -> thuế 0;
        // thực nhận = 13846154-1260000 = 12586154
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("12000000", 1);

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        List<AttendanceRepository.MonthlyAttendanceRow> attRows = List.of(attendance("26", "4"));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.employeeCount()).isEqualTo(1);
        assertThat(table.finalized()).isFalse();
        // DB test không seed ngày lễ nào trong năm nên chỉ còn đúng cảnh báo thiếu lễ
        assertThat(table.warnings()).allMatch(w -> w.contains("ngày lễ"));
        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("12000000"));
        assertThat(table.rows().get(0).otAmount()).isEqualByComparingTo(new BigDecimal("346154"));
        assertThat(table.rows().get(0).grossIncome()).isEqualByComparingTo(new BigDecimal("13846154"));
        assertThat(table.rows().get(0).insuranceDeduction()).isEqualByComparingTo(new BigDecimal("1260000"));
        assertThat(table.rows().get(0).pitAmount()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("12586154"));
        assertThat(table.totalNet()).isEqualByComparingTo(new BigDecimal("12586154"));
    }

    @Test
    void progressivePit_MarginalBrackets() {
        // 12M chịu thuế = 5M×5% + 5M×10% + 2M×15% = 1050000
        List<PayrollService.PitBracket> brackets = List.of(
                new PayrollService.PitBracket(new BigDecimal("5000000"), new BigDecimal("5")),
                new PayrollService.PitBracket(new BigDecimal("10000000"), new BigDecimal("10")),
                new PayrollService.PitBracket(new BigDecimal("18000000"), new BigDecimal("15")));

        assertThat(payrollService.progressivePit(new BigDecimal("12000000"), brackets))
                .isEqualByComparingTo(new BigDecimal("1050000"));
        assertThat(payrollService.progressivePit(new BigDecimal("3000000"), brackets))
                .isEqualByComparingTo(new BigDecimal("150000"));
        assertThat(payrollService.progressivePit(BigDecimal.ZERO, brackets))
                .isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void settle_UnpaidOver14DaysSkipsInsurance() {
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("12000000"));
        payroll.setAttendanceSalary(new BigDecimal("12000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("12000000", 0);

        payrollService.settle(payroll, emp, rules, 15, new ArrayList<>());

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void settle_InsuranceCappedAt20xBaseSalary() {
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("60000000"));
        payroll.setAttendanceSalary(new BigDecimal("60000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("60000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        // BHXH+BHYT trần 50.6M (4807000) + BHTN trên 60M (600000) = 5407000
        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("5407000"));
    }

    @Test
    void settle_BhtnCappedSeparately() {
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("120000000"));
        payroll.setAttendanceSalary(new BigDecimal("120000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("120000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        // BHXH+BHYT trần 50.6M (4807000) + BHTN trần 106.2M (1062000) = 5869000
        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("5869000"));
    }

    @Test
    void settle_ProbationSkipsBhtn() {
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("12000000"));
        payroll.setAttendanceSalary(new BigDecimal("12000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("12000000", 0);
        emp.setContractType(ContractType.PROBATION);
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        // chỉ BHXH+BHYT 12M * 9.5% = 1140000, không trừ BHTN
        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("1140000"));
        assertThat(warnings).anyMatch(w -> w.contains("thử việc"));
    }

    @Test
    void settle_OtExemptFromPit() {
        // Lương 30M đủ công + OT 20h thường (4326923): OT miễn thuế nên
        // chịu thuế = 34326923-3150000-15500000-4326923 = 11350000;
        // thuế = 10M×5% + 1.35M×10% = 635000; thực nhận = 30541923
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("30000000"));
        payroll.setAttendanceSalary(new BigDecimal("30000000"));
        payroll.setOtAmount(new BigDecimal("4326923"));
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("30000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("30541923"));
    }

    @Test
    void settle_HolidayPayExemptFromPit() {
        // Lương 26M + làm lễ 3750000 + phụ cấp 1.5M (gồm ăn trưa 700k):
        // lễ và ăn trưa miễn thuế nên chịu thuế = 31250000-2730000-15500000-3750000-700000 = 8570000;
        // thuế = 428500; thực nhận = 28091500
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("26000000"));
        payroll.setAttendanceSalary(new BigDecimal("26000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(new BigDecimal("3750000"));
        payroll.setAllowance(new BigDecimal("1500000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("26000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("28091500"));
    }

    @Test
    void settle_LunchExemptCapped() {
        // Phụ cấp 2M nhưng ăn trưa trong rule chỉ 700k: miễn đúng 700k.
        // Tổng 32M − BH 3150000 − giảm trừ 15.5M − ăn 700k = 12650000 chịu thuế;
        // thuế = 500000 + 265000 = 765000; thực nhận = 28085000
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("30000000"));
        payroll.setAttendanceSalary(new BigDecimal("30000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(new BigDecimal("2000000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("30000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("28085000"));
    }

    @Test
    void settle_BhtnCapByRegion() {
        // Vùng IV trần BHTN 74tr: lương 120tr → BHXH/BHYT 50.6M×9.5% (4807000)
        // + BHTN 74M×1% (740000) = 5547000
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("120000000"));
        payroll.setAttendanceSalary(new BigDecimal("120000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("120000000", 0);
        emp.setRegion(Region.VUNG_IV);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("5547000"));
    }

    @Test
    void settle_BelowRegionalMinWageWarns() {
        // Lương 3tr dưới sàn vùng IV (3.7tr): vẫn tính nhưng cảnh báo
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("3000000"));
        payroll.setAttendanceSalary(new BigDecimal("3000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("3000000", 0);
        emp.setRegion(Region.VUNG_IV);
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("315000"));
        assertThat(warnings).anyMatch(w -> w.contains("tối thiểu vùng"));
    }

    @Test
    void loadRules_2025UsesOldLaw() {
        when(salaryRuleRepository.findAll()).thenReturn(oldRules2024());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2025, 6, 30));

        assertThat(rules.selfDeduction()).isEqualByComparingTo(new BigDecimal("11000000"));
        assertThat(rules.dependentDeduction()).isEqualByComparingTo(new BigDecimal("4400000"));
        assertThat(rules.insuranceCap()).isEqualByComparingTo(new BigDecimal("46800000"));
        assertThat(rules.minWages().get("VUNG_I")).isEqualByComparingTo(new BigDecimal("4960000"));
        assertThat(payrollService.bhtnCapOf(rules, Region.VUNG_I))
                .isEqualByComparingTo(new BigDecimal("99200000"));
        assertThat(rules.pitBrackets()).hasSize(7);
    }

    @Test
    void loadRules_2026UsesNewLaw() {
        // DB sau migration: dòng cũ đã đóng effective_to + dòng mới 2026
        List<SalaryRule> migrated = new ArrayList<>(oldRules2024().stream()
                .map(r -> {
                    if ((r.getRuleType().equals("DEDUCTION") && (r.getRuleKey().equals("SELF") || r.getRuleKey().equals("DEPENDENT")))
                            || (r.getRuleType().equals("CALC") && (r.getRuleKey().equals("BHTN_CAP") || r.getRuleKey().equals("INSURANCE_CAP")))
                            || r.getRuleType().equals("PIT_BRACKET")) {
                        r.setEffectiveTo(r.getRuleKey().equals("INSURANCE_CAP")
                                ? LocalDate.of(2026, 6, 30) : LocalDate.of(2025, 12, 31));
                    }
                    return r;
                }).toList());
        migrated.addAll(standardRules());
        when(salaryRuleRepository.findAll()).thenReturn(migrated);
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2026, 9, 30));

        assertThat(rules.selfDeduction()).isEqualByComparingTo(new BigDecimal("15500000"));
        assertThat(rules.dependentDeduction()).isEqualByComparingTo(new BigDecimal("6200000"));
        assertThat(rules.insuranceCap()).isEqualByComparingTo(new BigDecimal("50600000"));
        assertThat(rules.minWages().get("VUNG_I")).isEqualByComparingTo(new BigDecimal("5310000"));
        assertThat(payrollService.bhtnCapOf(rules, Region.VUNG_I))
                .isEqualByComparingTo(new BigDecimal("106200000"));
        assertThat(payrollService.bhtnCapOf(rules, Region.VUNG_IV))
                .isEqualByComparingTo(new BigDecimal("74000000"));
        assertThat(payrollService.bhtnCapOf(rules, null))
                .isEqualByComparingTo(new BigDecimal("106200000"));
        assertThat(rules.holidayMultiplier()).isEqualByComparingTo(new BigDecimal("3"));
        assertThat(rules.weekendMultiplier()).isEqualByComparingTo(new BigDecimal("2"));
        assertThat(rules.otMonthCap()).isEqualByComparingTo(new BigDecimal("40"));
        assertThat(rules.otYearCap()).isEqualByComparingTo(new BigDecimal("200"));
        assertThat(rules.vangLaiThreshold()).isEqualByComparingTo(new BigDecimal("5000000"));
        assertThat(rules.vangLaiRate()).isEqualByComparingTo(new BigDecimal("10"));
        assertThat(rules.nonResidentRate()).isEqualByComparingTo(new BigDecimal("20"));
        assertThat(rules.lunchAllowance()).isEqualByComparingTo(new BigDecimal("700000"));
        assertThat(rules.lunchExemptCap()).isEqualByComparingTo(new BigDecimal("1200000"));
        assertThat(rules.pitBrackets()).hasSize(5);
        // 40M chịu thuế = 10M×5% + 20M×10% + 10M×20% = 4500000
        assertThat(payrollService.progressivePit(new BigDecimal("40000000"), rules.pitBrackets()))
                .isEqualByComparingTo(new BigDecimal("4500000"));
    }

    @Test
    void settle_NoTaxCodeSkipsPitWithWarning() {
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("30000000"));
        payroll.setAttendanceSalary(new BigDecimal("30000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("30000000", 0);
        emp.setPersonalTaxCode(null);
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        // Tổng 30M - bảo hiểm 3150000 - giảm trừ 15.5M = 11350000 vẫn chịu thuế nhưng thiếu MST -> thuế 0 + cảnh báo
        assertThat(payroll.getNetSalary())
                .isEqualByComparingTo(new BigDecimal("30000000")
                        .subtract(new BigDecimal("3150000")));
        assertThat(warnings).anyMatch(w -> w.contains("mã số thuế"));
    }

    @Test
    void calculate_HolidayOffPaid() {
        // Lương 26M (1M/ngày), không có công thường, 2 ngày lễ nghỉ + 1 lễ rơi vào Chủ nhật:
        // công hưởng lương = 2, lương chính 2M, không có lương lễ
        YearMonth month = YearMonth.now().minusMonths(1);
        LocalDate d1 = firstWeekday(month, 1);
        LocalDate d2 = firstWeekday(month, 2);
        LocalDate sunday = month.atDay(1);
        while (sunday.getDayOfWeek() != DayOfWeek.SUNDAY) {
            sunday = sunday.plusDays(1);
        }
        Employee emp = employee("26000000", 0);

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any()))
                .thenReturn(List.of(holiday(d1, "Lễ 1"), holiday(d2, "Lễ 2"), holiday(sunday, "Lễ CN")));
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(List.of());
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        long expectedOff = java.util.stream.Stream.of(d1, d2, sunday)
                .filter(d -> d.getDayOfWeek() != DayOfWeek.SUNDAY).count();
        assertThat(table.rows().get(0).mainSalary())
                .isEqualByComparingTo(new BigDecimal("1000000").multiply(BigDecimal.valueOf(expectedOff)));
        assertThat(table.rows().get(0).holidayAmount()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void calculate_HolidayWork300Percent() {
        // Lương 26M (1M/ngày, 125k/giờ), đi làm 1 công lễ + 2h OT lễ:
        // lương lễ = 1M×1×3 + 125k×2×3 = 3750000; công lễ nghỉ = 0 vì đã đi làm
        YearMonth month = YearMonth.now().minusMonths(1);
        LocalDate hd = firstWeekday(month, 3);
        Employee emp = employee("26000000", 0);
        List<AttendanceRepository.MonthlyAttendanceRow> attRows = List.of(attendanceHoliday("1", "2"));
        List<AttendanceRepository.HolidayWorkRow> workedRows = List.of(holidayWork(1L, hd));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any()))
                .thenReturn(List.of(holiday(hd, "Lễ")));
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(workedRows);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).holidayDays()).isEqualByComparingTo(BigDecimal.ONE);
        assertThat(table.rows().get(0).holidayAmount()).isEqualByComparingTo(new BigDecimal("3750000"));
        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).grossIncome()).isEqualByComparingTo(new BigDecimal("5250000"));
    }

    @Test
    void calculate_HolidayOnUnpaidLeaveNotPaid() {
        // Ngày lễ trùng nghỉ không lương thì không hưởng lương lễ:
        // lễ duy nhất trong kỳ bị trừ → công hưởng lương 0, lương chính 0
        YearMonth month = YearMonth.now().minusMonths(1);
        LocalDate d1 = firstWeekday(month, 1);
        Employee emp = employee("26000000", 0);
        List<LeaveRequest> leaves =
                List.of(unpaidLeave(emp, d1, d1));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any()))
                .thenReturn(List.of(holiday(d1, "Lễ")));
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(List.of());
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(leaves);
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.warnings()).anyMatch(w -> w.contains("tạm tính 0 công"));
    }

    @Test
    void calculate_WeekendWork200Percent() {
        // Lương 26M, làm Chủ nhật 1 công + 2h OT: công thường tách CN ra nên
        // lương chính 0; lương CN = 1M×1×2 + 125k×2×2 = 2500000;
        // tổng 4M (kèm phụ cấp) − BH 2.73M → thực nhận 1270000 (thuế 0)
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("26000000", 0);
        List<AttendanceRepository.MonthlyAttendanceRow> attRows =
                List.of(attendanceTotal("1", "2", "0", "0"));
        List<AttendanceRepository.WeekendRow> weekendRows = List.of(weekend("1", "2"));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(attendanceRepository.sumWeekend(any())).thenReturn(weekendRows);
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(List.of());
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).weekendDays()).isEqualByComparingTo(BigDecimal.ONE);
        assertThat(table.rows().get(0).weekendAmount()).isEqualByComparingTo(new BigDecimal("2500000"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("1270000"));
    }

    @Test
    void calculate_SundayHolidayUsesHolidayRate() {
        // Lễ rơi vào Chủ nhật mà đi làm (dòng HOLIDAY): hưởng hệ số lễ 300%,
        // không lẫn vào hệ số cuối tuần 200%
        YearMonth month = YearMonth.now().minusMonths(1);
        LocalDate sun = month.atDay(1);
        while (sun.getDayOfWeek() != DayOfWeek.SUNDAY) {
            sun = sun.plusDays(1);
        }
        Employee emp = employee("26000000", 0);
        List<AttendanceRepository.MonthlyAttendanceRow> attRows =
                List.of(attendanceHoliday("1", "0"));
        List<AttendanceRepository.HolidayWorkRow> workedRows = List.of(holidayWork(1L, sun));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(attendanceRepository.sumWeekend(any())).thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any()))
                .thenReturn(List.of(holiday(sun, "Lễ CN")));
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(workedRows);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).holidayAmount()).isEqualByComparingTo(new BigDecimal("3000000"));
        assertThat(table.rows().get(0).weekendAmount()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void unpaidDaysMap_CountsWorkingDaysOnly() {
        // Nghỉ 01–16/09/2026 (16 ngày lịch, gồm CN 06 và 13/09) → 14 ngày làm việc
        LocalDate first = LocalDate.of(2026, 9, 1);
        LocalDate last = LocalDate.of(2026, 9, 30);
        Employee emp = employee("12000000", 0);
        List<LeaveRequest> leaves =
                List.of(unpaidLeave(emp, first, LocalDate.of(2026, 9, 16)));
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(leaves);
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());

        assertThat(payrollService.unpaidDaysMap(first, last, DayOfWeek.SUNDAY).get(1L)).isEqualTo(14L);
    }

    @Test
    void calculate_BlocksUnfinalizedAttendance() {
        YearMonth month = YearMonth.now().minusMonths(1);
        when(attendancePeriodRepository.findById(any())).thenReturn(Optional.empty());

        assertThatThrownBy(() -> payrollService.calculate(month.toString()))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("ATTENDANCE_NOT_FINALIZED"));
    }

    @Test
    void calculate_BlocksFinalizedPeriod() {
        givenAttendanceFinalized();
        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(true);

        assertThatThrownBy(() -> payrollService.calculate(YearMonth.now().minusMonths(1).toString()))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_ALREADY_FINALIZED"));
    }

    @Test
    void calculate_BlocksCurrentMonth() {
        assertThatThrownBy(() -> payrollService.calculate(YearMonth.now().toString()))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PERIOD_NOT_CLOSED"));
    }

    @Test
    void calculate_RequiresMonth() {
        assertThatThrownBy(() -> payrollService.calculate(null))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("MONTH_REQUIRED"));
    }

    @Test
    void settle_NonResidentFlat20() {
        // Không cư trú: tổng 31.5M (30M + phụ cấp 1.5M), BH 3150000,
        // thuế 20% × 31.5M = 6300000 (không giảm trừ); thực nhận 22050000
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("30000000"));
        payroll.setAttendanceSalary(new BigDecimal("30000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(new BigDecimal("1500000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("30000000", 0);
        emp.setResident(false);
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("3150000"));
        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("22050000"));
        assertThat(warnings).anyMatch(w -> w.contains("không cư trú"));
    }

    @Test
    void settle_ShortFixedTermSkipsBhtnAndFlatPit() {
        // HĐ 01/01–28/02/2026 (dưới 3 tháng): chỉ BHXH+BHYT 12M × 9.5% = 1140000,
        // vãng lai 10% × 12M = 1200000; thực nhận 9660000
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("12000000"));
        payroll.setAttendanceSalary(new BigDecimal("12000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("12000000", 0);
        emp.setStartDate(LocalDate.of(2026, 1, 1));
        emp.setEndDate(LocalDate.of(2026, 2, 28));
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("1140000"));
        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("9660000"));
        assertThat(warnings).anyMatch(w -> w.contains("dưới 3 tháng"));
    }

    @Test
    void settle_ShortContractBelowThresholdNoPit() {
        // HĐ ngắn hạn nhưng tổng 4M dưới ngưỡng 5tr/lần: chưa khấu trừ
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("4000000"));
        payroll.setAttendanceSalary(new BigDecimal("4000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("4000000", 0);
        emp.setContractType(ContractType.PROBATION);
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        // BH 4M × 9.5% = 380000 (thử việc không đóng BHTN); thực nhận 3620000
        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("380000"));
        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("3620000"));
    }

    @Test
    void settle_OtExcessAboveMonthlyCapTaxed() {
        // Tổng 60h OT vượt trần 40h: chỉ miễn 40/60 tiền OT (4326923 × 2/3 = 2884615),
        // chịu thuế = 34326923-3150000-15500000-2884615 = 12792308;
        // thuế = 500000 + 279231 = 779231; thực nhận = 30397692
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("30000000"));
        payroll.setAttendanceSalary(new BigDecimal("30000000"));
        payroll.setOtAmount(new BigDecimal("4326923"));
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("30000000", 0);
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings, new BigDecimal("60"));

        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("30397692"));
        assertThat(warnings).anyMatch(w -> w.contains("vượt"));
    }

    @Test
    void calculate_YearOtCapWarns() {
        // Lũy kế OT từ đầu năm 210h vượt trần 200h/năm: cảnh báo ở bảng chưa chốt
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("26000000", 0);
        List<AttendanceRepository.MonthlyAttendanceRow> attRows =
                List.of(attendanceTotal("26", "0", "0", "0"));
        List<AttendanceRepository.YearOtRow> yearRows = List.of(yearOt("210"));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(attendanceRepository.sumOtYearToDate(any(), any())).thenReturn(yearRows);
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.warnings()).anyMatch(w -> w.contains("200"));
    }

    @Test
    void settle_SickLeaveOver14DaysSkipsInsurance() {
        // Nghỉ ốm 01–20/09/2026 (20 ngày lịch trừ CN 06, 13 và 20/09) → 17 ngày làm việc:
        // tháng đó không đóng bảo hiểm
        LocalDate first = LocalDate.of(2026, 9, 1);
        LocalDate last = LocalDate.of(2026, 9, 30);
        Employee emp = employee("12000000", 0);
        List<LeaveRequest> leaves = List.of(
                leaveOf(emp, LeaveType.SICK, first,
                        LocalDate.of(2026, 9, 20)));
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenAnswer(inv -> {
                    LeaveType t = inv.getArgument(1);
                    return t == LeaveType.SICK ? leaves : List.of();
                });
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());

        assertThat(payrollService.unpaidDaysMap(first, last, DayOfWeek.SUNDAY).get(1L)).isEqualTo(17L);
    }

    @Test
    void settle_ProbationBelow85PercentWarns() {
        // Dữ liệu cũ: thử việc 12M trên lương chính thức 15M (80%) → cảnh báo 85% (Đ26 BLLĐ)
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("12000000"));
        payroll.setAttendanceSalary(new BigDecimal("12000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(BigDecimal.ZERO);
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("12000000", 0);
        emp.setContractType(ContractType.PROBATION);
        emp.setOfficialSalary(new BigDecimal("15000000"));
        List<String> warnings = new ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        assertThat(warnings).anyMatch(w -> w.contains("85%"));
    }

    @Test
    void settle_DocExample60M() {
        // Ví dụ trong tài liệu (kỳ 09/2026, vùng I, đủ công, 0 NPT, phụ cấp 1.5M gồm ăn trưa 700k):
        // tổng 61.5M − BH 5407000 − giảm trừ 15.5M − ăn trưa 700k = 39893000 chịu thuế;
        // thuế = 500000 + 2000000 + 1978600 = 4478600; thực nhận = 51614400
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2026, 9, 30));
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("60000000"));
        payroll.setAttendanceSalary(new BigDecimal("60000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setAllowance(new BigDecimal("1500000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("60000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("5407000"));
        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("51614400"));
    }

    @Test
    void settle_NightPayExemptFromPit() {
        // Lương 26M + phụ trội đêm 350000 + phụ cấp 1.5M (ăn trưa 700k):
        // tiền đêm miễn thuế nên chịu thuế = 27850000-2730000-15500000-350000-700000 = 8570000;
        // thuế = 428500; thực nhận = 24691500
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.now());
        Payroll payroll = new Payroll();
        payroll.setBaseSalary(new BigDecimal("26000000"));
        payroll.setAttendanceSalary(new BigDecimal("26000000"));
        payroll.setOtAmount(BigDecimal.ZERO);
        payroll.setHolidayAmount(BigDecimal.ZERO);
        payroll.setWeekendAmount(BigDecimal.ZERO);
        payroll.setNightAmount(new BigDecimal("350000"));
        payroll.setAllowance(new BigDecimal("1500000"));
        payroll.setOtherDeduction(BigDecimal.ZERO);
        Employee emp = employee("26000000", 0);

        payrollService.settle(payroll, emp, rules, 0, new ArrayList<>());

        assertThat(payroll.getNetSalary()).isEqualByComparingTo(new BigDecimal("24691500"));
    }

    @Test
    void calculate_NightPay30Percent() {
        // Lương 26M (125k/giờ), 26 công + 8h đêm thường:
        // phụ trội đêm = 125000 × 8 × 0,3 = 300000;
        // tổng 27.8M − BH 2.73M − thuế 428.500 → thực nhận 24.641.500
        // (chịu thuế 8.570.000 × 5% = 428.500)
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("26000000", 0);
        AttendanceRepository.MonthlyAttendanceRow row =
                mock(AttendanceRepository.MonthlyAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDays()).thenReturn(new BigDecimal("26"));
        when(row.getOtHours()).thenReturn(BigDecimal.ZERO);
        when(row.getHolidayDays()).thenReturn(BigDecimal.ZERO);
        when(row.getHolidayOtHours()).thenReturn(BigDecimal.ZERO);
        when(row.getNightHours()).thenReturn(new BigDecimal("8"));
        when(row.getNightOtHours()).thenReturn(BigDecimal.ZERO);
        List<AttendanceRepository.MonthlyAttendanceRow> attRows = List.of(row);

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).nightAmount()).isEqualByComparingTo(new BigDecimal("300000"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("24641500"));
    }

    @Test
    void unpaidDaysMap_CountsAttendanceLeaveZero() {        // Ngày LEAVE công 0 ghi trên bảng công (không có đơn) vẫn tính là ngày không lương
        LocalDate first = LocalDate.of(2026, 9, 1);
        LocalDate last = LocalDate.of(2026, 9, 30);
        AttendanceRepository.UnpaidAttendanceRow row =
                mock(AttendanceRepository.UnpaidAttendanceRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getWorkDate()).thenReturn(LocalDate.of(2026, 9, 2));
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of(row));
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());

        assertThat(payrollService.unpaidDaysMap(first, last, DayOfWeek.SUNDAY).get(1L)).isEqualTo(1L);
    }

    private static AttendanceRepository.YearOtRow yearOt(String hours) {
        AttendanceRepository.YearOtRow row = mock(AttendanceRepository.YearOtRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getYearOtHours()).thenReturn(new BigDecimal(hours));
        return row;
    }

    @Test
    void calculate_HourlyPay() {
        // Đơn giá 50.000đ/giờ, 22 công + 4h OT thường:
        // chính = 400.000 × 22 = 8.800.000; OT = 50.000 × 4 × 1,5 = 300.000;
        // tổng 10.600.000 − BH 630.000 → thực nhận 9.970.000 (thuế 0)
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("6000000", 0);
        emp.setPayBasis(PayBasis.HOURLY);
        emp.setPayRate(new BigDecimal("50000"));
        List<AttendanceRepository.MonthlyAttendanceRow> attRows =
                List.of(attendanceTotal("22", "4", "0", "0"));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("8800000"));
        assertThat(table.rows().get(0).otAmount()).isEqualByComparingTo(new BigDecimal("300000"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("9970000"));
    }

    @Test
    void calculate_DailyPay() {
        // Đơn giá 300.000đ/ngày, 22 công: chính 6.600.000;
        // tổng 8.100.000 − BH 630.000 → thực nhận 7.470.000 (thuế 0)
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("6000000", 0);
        emp.setPayBasis(PayBasis.DAILY);
        emp.setPayRate(new BigDecimal("300000"));
        List<AttendanceRepository.MonthlyAttendanceRow> attRows =
                List.of(attendanceTotal("22", "0", "0", "0"));

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("6600000"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("7470000"));
    }

    @Test
    void calculate_PiecePay() {
        // Sản lượng 20.000.000/20 ngày, không lễ nghỉ:
        // chính 20.000.000; tổng 21.500.000 − BH 630.000 − ăn trưa 700.000 − thuế 233.500 → 20.636.500
        // (chịu thuế 4.670.000 × 5% = 233.500)
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("6000000", 0);
        emp.setPayBasis(PayBasis.PIECE);
        ProductionRecordRepository.PieceTotalRow piece =
                mock(ProductionRecordRepository.PieceTotalRow.class);
        when(piece.getEmployeeId()).thenReturn(1L);
        when(piece.getPieceTotal()).thenReturn(new BigDecimal("20000000"));
        when(piece.getPieceDays()).thenReturn(20L);

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(List.of());
        when(productionRecordRepository.sumPieceByPeriod(any(), any())).thenReturn(List.of(piece));
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("20000000"));
        assertThat(table.rows().get(0).pitAmount()).isEqualByComparingTo(new BigDecimal("233500"));
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("20636500"));
        assertThat(table.warnings()).anyMatch(w -> w.contains("phụ trội"));
    }

    @Test
    void calculate_HourlyMissingRateWarns() {
        // Trả theo giờ nhưng chưa có đơn giá: lương chính 0 + cảnh báo
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("6000000", 0);
        emp.setPayBasis(PayBasis.HOURLY);
        emp.setPayRate(null);

        when(payrollRepository.existsByPeriodAndRunTypeAndStatusIn(any(), eq(RunType.OFFICIAL), any())).thenReturn(false);
        givenAttendanceFinalized();
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriodAndRunType(any(), any(), eq(RunType.OFFICIAL))).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.warnings()).anyMatch(w -> w.contains("đơn giá"));
    }
}
