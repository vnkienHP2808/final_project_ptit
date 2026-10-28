package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;

@ExtendWith(MockitoExtension.class)
class DashboardStaffCostServiceTest {

    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    PayrollRepository payrollRepository;

    @InjectMocks
    DashboardStaffCostService staffCostService;

    @Test
    void getStaffCost_ReturnsFinalPayroll() {
        YearMonth month = YearMonth.of(2026, 10);
        when(payrollRepository.countPayrolled(eq("2026-10"), eq(finalPayroll())))
                .thenReturn(10L);
        when(payrollRepository.sumNetSalary(eq("2026-10"), eq(finalPayroll())))
                .thenReturn(new BigDecimal("95000000"));

        StaffCostResponse result = staffCostService.getStaffCost(month);

        assertThat(result.month()).isEqualTo(month);
        assertThat(result.employeeCount()).isEqualTo(10L);
        assertThat(result.totalCost()).isEqualByComparingTo(new BigDecimal("95000000"));
        assertThat(result.estimated()).isFalse();
    }

    @Test
    void getStaffCost_FallsBackToBaseSalary() {
        // Tháng 9/2026 (30 ngày): 1 người làm cả tháng 12M, 1 người vào 15/09 lương 8M,
        // 1 người nghỉ 20/09 lương 10M -> 12M + 8M×16/30 + 10M×20/30 = 22933333.34
        YearMonth month = YearMonth.of(2026, 9);
        List<EmployeeRepository.ActiveSalaryRow> rows = List.of(
                salaryRow("12000000", LocalDate.of(2025, 1, 1), null),
                salaryRow("8000000", LocalDate.of(2026, 9, 15), null),
                salaryRow("10000000", LocalDate.of(2025, 6, 1), LocalDate.of(2026, 9, 20)));
        when(payrollRepository.countPayrolled(eq("2026-09"), any())).thenReturn(0L);
        when(employeeRepository.findActiveSalaries(month.atDay(1), month.atEndOfMonth()))
                .thenReturn(rows);
        when(employeeRepository.countActive(month.atDay(1), month.atEndOfMonth())).thenReturn(3L);

        StaffCostResponse result = staffCostService.getStaffCost(month);

        assertThat(result.month()).isEqualTo(month);
        assertThat(result.employeeCount()).isEqualTo(3L);
        assertThat(result.totalCost()).isEqualByComparingTo(new BigDecimal("22933333.34"));
        assertThat(result.estimated()).isTrue();
    }

    @Test
    void costForPeriod_ProratesByDaysInMonth() {
        List<EmployeeRepository.ActiveSalaryRow> rows =
                List.of(salaryRow("31000000", LocalDate.of(2026, 10, 1), null));
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        when(employeeRepository.findActiveSalaries(
                eq(LocalDate.of(2026, 10, 1)), eq(LocalDate.of(2026, 10, 31))))
                .thenReturn(rows);

        BigDecimal expected = new BigDecimal("31000000")
                .multiply(BigDecimal.valueOf(12))
                .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP);

        assertThat(staffCostService.costForPeriod(LocalDate.of(2026, 10, 1), LocalDate.of(2026, 10, 12)))
                .isEqualByComparingTo(expected);
    }

    @Test
    void costForPeriod_OnlyCountsMonthsWithCost() {
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        when(payrollRepository.countPayrolled(eq("2026-10"), any())).thenReturn(2L);
        when(payrollRepository.sumNetSalary(eq("2026-10"), any()))
                .thenReturn(new BigDecimal("31000000"));

        // Kỳ năm: tháng 1-9 chưa có lương -> 0; tháng 10 chỉ tính 12 ngày giao với kỳ.
        BigDecimal expected = new BigDecimal("31000000")
                .multiply(BigDecimal.valueOf(12))
                .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP);

        assertThat(staffCostService.costForPeriod(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 10, 12)))
                .isEqualByComparingTo(expected);
    }

    @Test
    void costForPeriod_SumsPayrollAcrossMonths() {
        when(payrollRepository.countPayrolled(eq("2026-09"), any())).thenReturn(1L);
        when(payrollRepository.sumNetSalary(eq("2026-09"), any()))
                .thenReturn(new BigDecimal("20000000"));
        when(payrollRepository.countPayrolled(eq("2026-10"), any())).thenReturn(1L);
        when(payrollRepository.sumNetSalary(eq("2026-10"), any()))
                .thenReturn(new BigDecimal("31000000"));

        BigDecimal expected = new BigDecimal("20000000")
                .add(new BigDecimal("31000000")
                        .multiply(BigDecimal.valueOf(12))
                        .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP));

        assertThat(staffCostService.costForPeriod(LocalDate.of(2026, 9, 1), LocalDate.of(2026, 10, 12)))
                .isEqualByComparingTo(expected);
    }

    @Test
    void dailyCost_AllocatesMonthlyCostPerDay() {
        Map<YearMonth, BigDecimal> monthly = Map.of(
                YearMonth.of(2026, 10), new BigDecimal("31000000"));

        Map<LocalDate, BigDecimal> daily = staffCostService.dailyCost(
                LocalDate.of(2026, 10, 1), LocalDate.of(2026, 10, 3), monthly);

        assertThat(daily).hasSize(3);
        assertThat(daily.get(LocalDate.of(2026, 10, 1))).isEqualByComparingTo("1000000");
        assertThat(daily.get(LocalDate.of(2026, 10, 2))).isEqualByComparingTo("1000000");
        assertThat(daily.get(LocalDate.of(2026, 10, 3))).isEqualByComparingTo("1000000");
    }

    private static EmployeeRepository.ActiveSalaryRow salaryRow(String base, LocalDate start, LocalDate end) {
        EmployeeRepository.ActiveSalaryRow row = mock(EmployeeRepository.ActiveSalaryRow.class);
        when(row.getBaseSalary()).thenReturn(new BigDecimal(base));
        when(row.getStartDate()).thenReturn(start);
        when(row.getEndDate()).thenReturn(end);
        return row;
    }

    private static List<PayrollStatus> finalPayroll() {
        return List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);
    }
}
