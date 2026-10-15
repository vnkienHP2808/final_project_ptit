package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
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

import com.smallbizmanager.backend.dto.response.PayrollTableResponse;
import com.smallbizmanager.backend.entity.AttendancePeriod;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.LeaveRequest;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.CoefficientBase;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.LeaveStatus;
import com.smallbizmanager.backend.enums.LeaveType;
import com.smallbizmanager.backend.enums.PayBasis;
import com.smallbizmanager.backend.enums.RunType;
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

// Tích hợp lương kiểu MISA: hệ số, lượt tạm ứng, KPI + khoản tùy chỉnh vào tổng thu nhập
@ExtendWith(MockitoExtension.class)
class MisaPayrollTest {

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

    private static List<SalaryRule> standardRules() {
        LocalDate y2026 = LocalDate.of(2026, 1, 1);
        LocalDate y2024 = LocalDate.of(2024, 1, 1);
        return List.of(
                rule("CALC", "WORKDAYS", "26", y2024),
                rule("OT", "OT_MULTIPLIER", "1.5", y2024),
                rule("INSURANCE", "BHXH", "8", y2024),
                rule("INSURANCE", "BHYT", "1.5", y2024),
                rule("INSURANCE", "BHTN", "1", y2024),
                rule("CALC", "INSURANCE_CAP", "46800000", y2024),
                rule("CALC", "MIN_WAGE_VUNG_I", "5310000", y2026),
                rule("CALC", "STATE_BASE_SALARY", "2530000", LocalDate.of(2026, 7, 1)),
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

    private static EmployeeAdvanceRepository.AdvanceTotalRow advanceTotal(String total) {
        EmployeeAdvanceRepository.AdvanceTotalRow row =
                mock(EmployeeAdvanceRepository.AdvanceTotalRow.class);
        when(row.getEmployeeId()).thenReturn(1L);
        when(row.getAdvanceTotal()).thenReturn(new BigDecimal(total));
        return row;
    }

    // Tháng 9/2026 đã chốt công; lượt chính thức
    private void givenSeptemberOfficial(Employee emp) {
        AttendancePeriod period = new AttendancePeriod();
        period.setFinalized(true);
        when(attendancePeriodRepository.findById(any())).thenReturn(Optional.of(period));
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        List<AttendanceRepository.MonthlyAttendanceRow> att = List.of(attendance("26", "0"));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(att);
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of());
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));
    }

    @Test
    void stoppage_CoefficientUsesConvertedBase() {
        // Ngừng việc 1 ngày của NV hệ số 2.5: 6.325.000 ÷ 26 = 243.269
        // (lương hồ sơ 6tr chỉ là căn cứ BH, không dùng tính ngừng việc)
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.COEFFICIENT);
        emp.setSalaryCoefficient(new BigDecimal("2.5"));
        emp.setCoefficientBase(CoefficientBase.STATE_BASE);
        givenSeptemberOfficial(emp);
        AttendanceRepository.UnpaidAttendanceRow stop =
                mock(AttendanceRepository.UnpaidAttendanceRow.class);
        when(stop.getEmployeeId()).thenReturn(1L);
        when(stop.getWorkDate()).thenReturn(LocalDate.of(2026, 9, 1));
        when(attendanceRepository.findStoppageDays(any(), any())).thenReturn(List.of(stop));

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).stoppageAmount())
                .isEqualByComparingTo(new BigDecimal("243269"));
    }

    @Test
    void coefficient_MissingWarns() {
        // Lương hệ số nhưng chưa nhập hệ số: lương 0 + cảnh báo rõ lý do
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.COEFFICIENT);
        givenSeptemberOfficial(emp);

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).warnings())
                .anyMatch(w -> w.contains("hệ số lương"));
    }

    @Test
    void coefficient_StateBaseConvertedToMonthly() {        // Hệ số 2.0 × lương cơ sở 2,53tr = 5,06tr/tháng; đủ 26/26 công → lương chính 5,06tr
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.COEFFICIENT);
        emp.setSalaryCoefficient(new BigDecimal("2.0"));
        emp.setCoefficientBase(CoefficientBase.STATE_BASE);
        givenSeptemberOfficial(emp);

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).baseSalary()).isEqualByComparingTo(new BigDecimal("5060000"));
        assertThat(table.rows().get(0).mainSalary()).isEqualByComparingTo(new BigDecimal("5060000"));
    }

    @Test
    void contract_ZeroCompletionPaysZero() {
        // 0% nghiệm thu (không đạt) giữ nguyên 0, không bị ép về 100% trả oan
        Employee emp = employee("6000000");
        emp.setPayBasis(PayBasis.CONTRACT);
        emp.setPayRate(new BigDecimal("10000000"));
        Payroll payroll =
                new Payroll();
        payroll.setContractCompletion(BigDecimal.ZERO);

        payrollService.payByContract(payroll, emp, null);

        assertThat(payroll.getAttendanceSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(payroll.getContractCompletion()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void advanceRow_TaxableDisplayedZero() {
        // Dòng tạm ứng không BH/thuế: thu nhập chịu thuế hiển thị 0 thay vì số âm
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        PayrollService.Rules rules =
                payrollService.loadRules(LocalDate.of(2026, 9, 30));
        Employee emp = employee("6000000");
        Payroll payroll =
                new Payroll();
        payroll.setPeriod("2026-09");
        payroll.setRunType(RunType.ADVANCE);
        payroll.setEmployee(emp);
        payroll.setAdvanceAmount(new BigDecimal("2000000"));

        var row = payrollService.toRow(payroll, rules, List.of(),
                BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO, BigDecimal.ZERO);

        assertThat(row.taxableIncome()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void fullMonthUnpaid_NoAllowance() {
        // Nghỉ không lương cả tháng 09/2026: không ngày công, không ngừng việc →
        // phụ cấp 0, thực nhận 0 (thay vì hưởng nguyên 1,5tr phụ cấp)
        Employee emp = employee("6000000");
        AttendancePeriod period = new AttendancePeriod();
        period.setFinalized(true);
        when(attendancePeriodRepository.findById(any())).thenReturn(Optional.of(period));
        when(salaryRuleRepository.findAll()).thenReturn(standardRules());
        when(employeeRepository.findByIsDeletedFalse()).thenReturn(List.of(emp));
        when(attendanceRepository.sumMonthly(any(), any())).thenReturn(List.of());
        LeaveRequest leave =
                new LeaveRequest();
        leave.setEmployee(emp);
        leave.setLeaveType(LeaveType.UNPAID);
        leave.setStatus(LeaveStatus.APPROVED);
        leave.setStartDate(LocalDate.of(2026, 9, 1));
        leave.setEndDate(LocalDate.of(2026, 9, 30));
        when(leaveRequestRepository.findApprovedOverlapping(any(), any(), any(), any()))
                .thenReturn(List.of(leave));
        when(publicHolidayRepository.findByHolidayDateBetween(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findHolidayWork(any(), any())).thenReturn(List.of());
        when(attendanceRepository.findUnpaidAttendanceDays(any(), any())).thenReturn(List.of());
        when(payrollRepository.save(any())).thenAnswer(inv -> inv.getArgument(0));

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).allowance()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).warnings())
                .anyMatch(w -> w.contains("phụ cấp tạm tính bằng 0"));
    }

    @Test
    void advanceRun_PayoutWithoutInsuranceOrTax() {        // Lượt tạm ứng: chi trước 2tr đã ghi nhận, không BH/thuế, thực nhận = 2tr
        Employee emp = employee("6000000");
        givenSeptemberOfficial(emp);
        List<EmployeeAdvanceRepository.AdvanceTotalRow> advances =
                List.of(advanceTotal("2000000"));
        when(advanceRepository.sumAdvancesByPeriod("2026-09")).thenReturn(advances);

        PayrollTableResponse table = payrollService.calculate("2026-09", RunType.ADVANCE);

        assertThat(table.rows()).hasSize(1);
        assertThat(table.rows().get(0).advanceAmount())
                .isEqualByComparingTo(new BigDecimal("2000000"));
        assertThat(table.rows().get(0).insuranceDeduction()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(table.rows().get(0).netSalary()).isEqualByComparingTo(new BigDecimal("2000000"));
    }

    @Test
    void officialRun_DeductsRecordedAdvances() {
        // Kỳ chính trừ 2tr tạm ứng đã ghi nhận vào thực nhận
        Employee emp = employee("6000000");
        givenSeptemberOfficial(emp);
        List<EmployeeAdvanceRepository.AdvanceTotalRow> advances =
                List.of(advanceTotal("2000000"));
        when(advanceRepository.sumAdvancesByPeriod("2026-09")).thenReturn(advances);

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).advanceAmount())
                .isEqualByComparingTo(new BigDecimal("2000000"));
    }

    @Test
    void kpiAndCustom_IncludedInGrossAndInsurance() {
        // KPI 500k + tùy chỉnh 300k (trong đó 100k đóng BH): tổng thu nhập +800k,
        // căn cứ BH 6tr + 100k → BH = 6,1tr × 10,5% = 640.500đ
        Employee emp = employee("6000000");
        givenSeptemberOfficial(emp);
        KpiRecordRepository.KpiTotalRow kpi = mock(KpiRecordRepository.KpiTotalRow.class);
        when(kpi.getEmployeeId()).thenReturn(1L);
        when(kpi.getKpiTotal()).thenReturn(new BigDecimal("500000"));
        when(kpiRecordRepository.sumKpiByPeriod("2026-09")).thenReturn(List.of(kpi));
        PayrollCustomItemRepository.CustomTotalRow custom =
                mock(PayrollCustomItemRepository.CustomTotalRow.class);
        when(custom.getEmployeeId()).thenReturn(1L);
        when(custom.getCustomTotal()).thenReturn(new BigDecimal("300000"));
        when(custom.getInsurableTotal()).thenReturn(new BigDecimal("100000"));
        when(customItemRepository.sumCustomByPeriod("2026-09")).thenReturn(List.of(custom));

        PayrollTableResponse table = payrollService.calculate("2026-09");

        assertThat(table.rows().get(0).kpiAmount()).isEqualByComparingTo(new BigDecimal("500000"));
        assertThat(table.rows().get(0).customAmount()).isEqualByComparingTo(new BigDecimal("300000"));
        assertThat(table.rows().get(0).insuranceDeduction())
                .isEqualByComparingTo(new BigDecimal("640500"));
    }
}
