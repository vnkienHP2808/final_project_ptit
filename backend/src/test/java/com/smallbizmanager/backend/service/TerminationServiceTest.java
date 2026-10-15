package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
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

import com.smallbizmanager.backend.dto.request.TerminationBenefitRequest;
import com.smallbizmanager.backend.entity.BhtnHistory;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.entity.SalaryRule;
import com.smallbizmanager.backend.enums.ContractType;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.enums.TerminationReason;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BhtnHistoryRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.SalaryRuleRepository;
import com.smallbizmanager.backend.repository.SeverancePaymentRepository;

@ExtendWith(MockitoExtension.class)
class TerminationServiceTest {

    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    PayrollRepository payrollRepository;
    @Mock
    BhtnHistoryRepository bhtnHistoryRepository;
    @Mock
    SeverancePaymentRepository severancePaymentRepository;
    @Mock
    SalaryRuleRepository salaryRuleRepository;

    @InjectMocks
    TerminationService terminationService;

    private static Employee employee(ContractType type, LocalDate start, String base) {
        Employee e = new Employee();
        e.setId(1L);
        e.setCode("NV-00001");
        e.setFullName("Nguyen Van Nghi Viec");
        e.setContractType(type);
        e.setStartDate(start);
        e.setBaseSalary(new BigDecimal(base));
        return e;
    }

    private static Payroll payroll(String period, String base) {
        Payroll p = new Payroll();
        p.setPeriod(period);
        p.setBaseSalary(new BigDecimal(base));
        return p;
    }

    @Test
    void roundHalfYear_OddMonths() {
        // Lẻ ≤ 6 tháng = 1/2 năm, trên 6 tháng = 1 năm
        assertThat(TerminationService.roundHalfYear(12)).isEqualTo(1.0);
        assertThat(TerminationService.roundHalfYear(14)).isEqualTo(1.5);
        assertThat(TerminationService.roundHalfYear(19)).isEqualTo(2.0);
        assertThat(TerminationService.roundHalfYear(2)).isEqualTo(0.5);
    }

    @Test
    void shortContract_SeveranceHalfMonthPerYear() {
        // Thử việc kéo dài 14 tháng (luôn diện ngắn hạn): 1 năm + lẻ 2 tháng = 1,5 năm
        // → 0,5 × 6tr × 1,5 = 4,5tr
        Employee e = employee(ContractType.PROBATION, LocalDate.of(2025, 8, 1), "6000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L)).thenReturn(List.of());

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN));

        assertThat(res.tenureMonths()).isEqualTo(14);
        assertThat(res.eligibleYears()).isEqualTo(1.5);
        assertThat(res.severanceAmount()).isEqualByComparingTo(new BigDecimal("4500000"));
        assertThat(res.payableAmount()).isEqualByComparingTo(new BigDecimal("4500000"));
    }

    @Test
    void averageWage_IncludesInsurableAllowances() {
        // base 6tr + phụ cấp riêng 1tr + công ty 500k → bình quân 7,5tr;
        // thâm niên 14 tháng thử việc = 1,5 năm → 0,5 × 7,5tr × 1,5 = 5,625tr
        Employee e = employee(ContractType.PROBATION, LocalDate.of(2025, 8, 1), "6000000");
        e.setInsurableAllowance(new BigDecimal("1000000"));
        var rule = new SalaryRule();
        rule.setRuleType("ALLOWANCE_INSURABLE");
        rule.setRuleKey("SENIORITY");
        rule.setRuleValue(new BigDecimal("500000"));
        rule.setEffectiveFrom(LocalDate.of(2026, 1, 1));
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L)).thenReturn(List.of(
                payroll("2026-09", "6000000"), payroll("2026-08", "6000000")));
        when(salaryRuleRepository.findAll()).thenReturn(List.of(rule));

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN));

        assertThat(res.avgWage()).isEqualByComparingTo(new BigDecimal("7500000"));
        assertThat(res.severanceAmount()).isEqualByComparingTo(new BigDecimal("5625000"));
    }

    @Test
    void averageWage_IgnoresAdvanceRuns() {
        // Dòng tạm ứng (base 0) không kéo bình quân 6 tháng xuống oan
        Employee e = employee(ContractType.FIXED_TERM, LocalDate.of(2024, 1, 1), "6000000");
        Payroll official = payroll("2026-09", "6000000");
        official.setRunType(RunType.OFFICIAL);
        Payroll advance = payroll("2026-09", "0");
        advance.setRunType(RunType.ADVANCE);
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L))
                .thenReturn(List.of(advance, official));
        when(salaryRuleRepository.findAll()).thenReturn(List.of());

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN));

        assertThat(res.avgWage()).isEqualByComparingTo(new BigDecimal("6000000"));
    }

    @Test
    void restructure_JobLossMinimum2Months() {
        // Mất việc do cơ cấu sau 24 tháng (HĐ dài hạn, chỉ giai đoạn thử việc tính):
        // đủ điều kiện 12 tháng nhưng tối thiểu 2 tháng lương
        Employee e = employee(ContractType.INDEFINITE, LocalDate.of(2024, 10, 1), "8000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L)).thenReturn(List.of(
                payroll("2026-09", "8000000"), payroll("2026-08", "8000000")));

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESTRUCTURE));

        assertThat(res.avgWage()).isEqualByComparingTo(new BigDecimal("8000000"));
        assertThat(res.jobLossAmount()).isEqualByComparingTo(new BigDecimal("16000000"));
        assertThat(res.payableAmount()).isEqualByComparingTo(new BigDecimal("16000000"));
    }

    @Test
    void contributedMonths_ExcludedFromSeverance() {
        // Thâm niên 14 tháng, 12 tháng đã đóng BHTN (6 từ bảng lương + 6 nhập tay):
        // đủ điều kiện 2 tháng = 0,5 năm → 0,5 × 6tr × 0,5 = 1,5tr
        Employee e = employee(ContractType.INDEFINITE, LocalDate.of(2025, 8, 1), "6000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L)).thenReturn(List.of());
        when(payrollRepository.findBhtnContributedPeriods(1L)).thenReturn(List.of(
                "2026-04", "2026-05", "2026-06", "2026-07", "2026-08", "2026-09"));
        var h = new BhtnHistory();
        h.setPeriod("2025-10");
        h.setAmount(new BigDecimal("60000"));
        var h2 = new BhtnHistory();
        h2.setPeriod("2025-11");
        h2.setAmount(new BigDecimal("60000"));
        var h3 = new BhtnHistory();
        h3.setPeriod("2025-12");
        h3.setAmount(new BigDecimal("60000"));
        var h4 = new BhtnHistory();
        h4.setPeriod("2026-01");
        h4.setAmount(new BigDecimal("60000"));
        var h5 = new BhtnHistory();
        h5.setPeriod("2026-02");
        h5.setAmount(new BigDecimal("60000"));
        var h6 = new BhtnHistory();
        h6.setPeriod("2026-03");
        h6.setAmount(new BigDecimal("60000"));
        when(bhtnHistoryRepository.findByEmployeeIdOrderByPeriodAsc(1L))
                .thenReturn(List.of(h, h2, h3, h4, h5, h6));

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN));

        assertThat(res.tenureMonths()).isEqualTo(14);
        assertThat(res.contributedMonths()).isEqualTo(12);
        assertThat(res.eligibleYears()).isEqualTo(0.5);
        assertThat(res.severanceAmount()).isEqualByComparingTo(new BigDecimal("1500000"));
    }

    @Test
    void restructure_Under12MonthsRejected() {
        Employee e = employee(ContractType.INDEFINITE, LocalDate.of(2026, 1, 1), "8000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));

        assertThatThrownBy(() -> terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESTRUCTURE)))
                .isInstanceOf(AppException.class)
                .matches(ex -> ((AppException) ex).getCode().equals("JOB_LOSS_NOT_ELIGIBLE"));
    }

    @Test
    void dismissed_NoSeverance() {
        // Sa thải (kỷ luật) không thuộc 8 trường hợp Đ34 được trợ cấp Đ46
        Employee e = employee(ContractType.INDEFINITE, LocalDate.of(2024, 1, 1), "8000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));

        assertThatThrownBy(() -> terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.DISMISSED)))
                .isInstanceOf(AppException.class)
                .matches(ex -> ((AppException) ex).getCode().equals("SEVERANCE_NOT_ELIGIBLE"));
    }

    @Test
    void resign_Under12MonthsRejected() {        // Đ46: thôi việc cũng yêu cầu đủ 12 tháng (trước đây trả cả khi chưa đủ)
        Employee e = employee(ContractType.INDEFINITE, LocalDate.of(2026, 1, 1), "8000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));

        assertThatThrownBy(() -> terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN)))
                .isInstanceOf(AppException.class)
                .matches(ex -> ((AppException) ex).getCode().equals("SEVERANCE_NOT_ELIGIBLE"));
    }

    @Test
    void previouslyPaid_SubtractedAutomatically() {
        // Thâm niên 14 tháng chưa đóng BHTN, đã hưởng 12 tháng: còn 2 tháng = 0,5 năm
        // → 0,5 × 6tr × 0,5 = 1,5tr (không cần trừ tay nữa)
        Employee e = employee(ContractType.PROBATION, LocalDate.of(2025, 8, 1), "6000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L)).thenReturn(List.of());
        when(severancePaymentRepository.sumCoveredMonths(1L)).thenReturn(12L);

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN));

        assertThat(res.previouslyPaidMonths()).isEqualTo(12);
        assertThat(res.eligibleYears()).isEqualTo(0.5);
        assertThat(res.severanceAmount()).isEqualByComparingTo(new BigDecimal("1500000"));
    }

    @Test
    void fullyPaid_ReturnsZero() {
        // Đã hưởng hết 14/14 tháng → còn 0, không âm
        Employee e = employee(ContractType.PROBATION, LocalDate.of(2025, 8, 1), "6000000");
        when(employeeRepository.findById(1L)).thenReturn(Optional.of(e));
        when(payrollRepository.findByEmployeeIdOrderByPeriodDesc(1L)).thenReturn(List.of());
        when(severancePaymentRepository.sumCoveredMonths(1L)).thenReturn(14L);

        var res = terminationService.calculate(
                new TerminationBenefitRequest(1L, LocalDate.of(2026, 9, 30), TerminationReason.RESIGN));

        assertThat(res.payableAmount()).isEqualByComparingTo(BigDecimal.ZERO);
    }
}
