package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttendanceRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.LeaveRequestRepository;
import com.smallbizmanager.backend.repository.PayrollAdjustmentRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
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
                rule("CALC", "BHTN_CAP", "106200000", LocalDate.of(2026, 1, 1), null),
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
                rule("CALC", "BHTN_CAP", "99200000"),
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

    @Test
    void calculate_FullHappyPath() {
        // Lương 12M, đủ 26 công, OT 4h, 1 người phụ thuộc:
        // chính 12M + OT 346154 + phụ cấp 1.5M = 13846154;
        // bảo hiểm 10.5% = 1260000; chịu thuế = 13846154-1260000-21700000 < 0 -> thuế 0;
        // thực nhận = 13846154-1260000 = 12586154
        YearMonth month = YearMonth.now().minusMonths(1);
        Employee emp = employee("12000000", 1);

        when(payrollRepository.existsByPeriodAndStatusIn(any(), any())).thenReturn(false);
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        List<AttendanceRepository.MonthlyAttendanceRow> attRows = List.of(attendance("26", "4"));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(attRows);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(payrollRepository.findByEmployeeIdAndPeriod(any(), any())).thenReturn(Optional.empty());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate(month.toString());

        assertThat(table.employeeCount()).isEqualTo(1);
        assertThat(table.finalized()).isFalse();
        assertThat(table.warnings()).isEmpty();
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

        payrollService.settle(payroll, emp, rules, 15, new java.util.ArrayList<>());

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

        payrollService.settle(payroll, emp, rules, 0, new java.util.ArrayList<>());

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

        payrollService.settle(payroll, emp, rules, 0, new java.util.ArrayList<>());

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
        List<String> warnings = new java.util.ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        // chỉ BHXH+BHYT 12M * 9.5% = 1140000, không trừ BHTN
        assertThat(payroll.getInsuranceDeduction()).isEqualByComparingTo(new BigDecimal("1140000"));
        assertThat(warnings).anyMatch(w -> w.contains("thử việc"));
    }

    @Test
    void loadRules_2025UsesOldLaw() {
        when(salaryRuleRepository.findAll()).thenReturn(oldRules2024());
        PayrollService.Rules rules = payrollService.loadRules(LocalDate.of(2025, 6, 30));

        assertThat(rules.selfDeduction()).isEqualByComparingTo(new BigDecimal("11000000"));
        assertThat(rules.dependentDeduction()).isEqualByComparingTo(new BigDecimal("4400000"));
        assertThat(rules.insuranceCap()).isEqualByComparingTo(new BigDecimal("46800000"));
        assertThat(rules.bhtnCap()).isEqualByComparingTo(new BigDecimal("99200000"));
        assertThat(rules.pitBrackets()).hasSize(7);
    }

    @Test
    void loadRules_2026UsesNewLaw() {
        // DB sau migration: dòng cũ đã đóng effective_to + dòng mới 2026
        java.util.List<SalaryRule> migrated = new java.util.ArrayList<>(oldRules2024().stream()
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
        assertThat(rules.bhtnCap()).isEqualByComparingTo(new BigDecimal("106200000"));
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
        List<String> warnings = new java.util.ArrayList<>();

        payrollService.settle(payroll, emp, rules, 0, warnings);

        // Tổng 30M - bảo hiểm 3150000 - giảm trừ 15.5M = 11350000 vẫn chịu thuế nhưng thiếu MST -> thuế 0 + cảnh báo
        assertThat(payroll.getNetSalary())
                .isEqualByComparingTo(new BigDecimal("30000000")
                        .subtract(new BigDecimal("3150000")));
        assertThat(warnings).anyMatch(w -> w.contains("mã số thuế"));
    }

    @Test
    void calculate_BlocksFinalizedPeriod() {
        when(payrollRepository.existsByPeriodAndStatusIn(any(), any())).thenReturn(true);

        assertThatThrownBy(() -> payrollService.calculate(YearMonth.now().minusMonths(1).toString()))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("PAYROLL_ALREADY_FINALIZED"));
    }

    @Test
    void calculate_BlocksCurrentMonth() {
        assertThatThrownBy(() -> payrollService.calculate(YearMonth.now().toString()))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("ATTENDANCE_NOT_FINALIZED"));
    }

    @Test
    void calculate_RequiresMonth() {
        assertThatThrownBy(() -> payrollService.calculate(null))
                .isInstanceOf(AppException.class)
                .matches(e -> ((AppException) e).getCode().equals("MONTH_REQUIRED"));
    }
}
