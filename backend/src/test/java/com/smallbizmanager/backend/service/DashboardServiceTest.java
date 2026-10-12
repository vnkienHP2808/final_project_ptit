package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.SupplierRepository;

@ExtendWith(MockitoExtension.class)
class DashboardServiceTest {

    @Mock
    InvoiceRepository invoiceRepository;
    @Mock
    PurchaseOrderRepository purchaseOrderRepository;
    @Mock
    SupplierRepository supplierRepository;
    @Mock
    ProductVariantRepository productVariantRepository;
    @Mock
    EmployeeRepository employeeRepository;
    @Mock
    PayrollRepository payrollRepository;

    @InjectMocks
    DashboardService dashboardService;

    @Test
    void resolveFromDate_CoversAllPeriods() {
        LocalDate today = LocalDate.of(2026, 10, 12); // thứ 2
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.TODAY, today))
                .isEqualTo(LocalDate.of(2026, 10, 12));
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.THIS_WEEK, today))
                .isEqualTo(LocalDate.of(2026, 10, 12));
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.THIS_MONTH, today))
                .isEqualTo(LocalDate.of(2026, 10, 1));
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.THIS_QUARTER, today))
                .isEqualTo(LocalDate.of(2026, 10, 1));
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.THIS_YEAR, today))
                .isEqualTo(LocalDate.of(2026, 1, 1));
    }

    @Test
    void resolveFromDate_MidQuarterAndMidWeek() {
        LocalDate friday = LocalDate.of(2026, 8, 14); // thứ 6, quý 3
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.THIS_WEEK, friday))
                .isEqualTo(LocalDate.of(2026, 8, 10));
        assertThat(DashboardService.resolveFromDate(DashboardPeriod.THIS_QUARTER, friday))
                .isEqualTo(LocalDate.of(2026, 7, 1));
    }

    @Test
    void getRevenueSummary_ProfitEqualsRevenueMinusCogsMinusStaffCost() {
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("1000"));
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("400"));
        when(invoiceRepository.countCompleted(any(), any(), eq("COMPLETED")))
                .thenReturn(5L);
        // Chưa chốt lương -> tạm tính theo lương cơ bản
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        when(employeeRepository.sumActiveBaseSalary(any(), any()))
                .thenReturn(new BigDecimal("30000000"));

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY);

        YearMonth month = YearMonth.now();
        BigDecimal expectedStaff = new BigDecimal("30000000")
                .multiply(BigDecimal.ONE)
                .divide(BigDecimal.valueOf(month.lengthOfMonth()), 2, RoundingMode.HALF_UP);
        assertThat(result.staffCost()).isEqualByComparingTo(expectedStaff);
        assertThat(result.profit()).isEqualByComparingTo(
                new BigDecimal("1000").subtract(new BigDecimal("400")).subtract(expectedStaff));
        assertThat(result.orderCount()).isEqualTo(5L);
    }

    @Test
    void getRevenueSummary_UsesFinalPayrollWhenAvailable() {
        YearMonth month = YearMonth.now();
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("1000"));
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("400"));
        when(invoiceRepository.countCompleted(any(), any(), eq("COMPLETED")))
                .thenReturn(5L);
        when(payrollRepository.countPayrolled(eq(month.toString()), any())).thenReturn(8L);
        when(payrollRepository.sumNetSalary(eq(month.toString()), any()))
                .thenReturn(new BigDecimal("31000000"));

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY);

        BigDecimal expectedStaff = new BigDecimal("31000000")
                .divide(BigDecimal.valueOf(month.lengthOfMonth()), 2, RoundingMode.HALF_UP);
        assertThat(result.staffCost()).isEqualByComparingTo(expectedStaff);
        verify(employeeRepository, never()).sumActiveBaseSalary(any(), any());
    }

    @Test
    void getRevenueSummary_ZeroStaffCostWhenNoEmployee() {
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("500"));
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("200"));
        when(invoiceRepository.countCompleted(any(), any(), eq("COMPLETED")))
                .thenReturn(2L);
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        when(employeeRepository.sumActiveBaseSalary(any(), any())).thenReturn(null);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.THIS_MONTH);

        assertThat(result.staffCost()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(result.profit()).isEqualByComparingTo(new BigDecimal("300"));
    }

    @Test
    void staffCostForPeriod_ProratesByDaysInMonth() {
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        when(employeeRepository.sumActiveBaseSalary(any(), any()))
                .thenReturn(new BigDecimal("31000000"));

        LocalDate today = LocalDate.of(2026, 10, 12);
        LocalDate fromDate = LocalDate.of(2026, 10, 1);
        long periodDays = ChronoUnit.DAYS.between(fromDate, today) + 1; // 12 ngày

        BigDecimal expected = new BigDecimal("31000000")
                .multiply(BigDecimal.valueOf(periodDays))
                .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP);

        assertThat(dashboardService.staffCostForPeriod(fromDate, today)).isEqualByComparingTo(expected);
    }

    @Test
    void staffCostForPeriod_OnlyOverlapsCurrentMonth() {
        when(payrollRepository.countPayrolled(eq("2026-10"), any())).thenReturn(2L);
        when(payrollRepository.sumNetSalary(eq("2026-10"), any()))
                .thenReturn(new BigDecimal("31000000"));

        // Kỳ THIS_YEAR bắt đầu từ tháng 1 -> chỉ tính 12 ngày giao với tháng 10
        BigDecimal expected = new BigDecimal("31000000")
                .multiply(BigDecimal.valueOf(12))
                .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP);

        assertThat(dashboardService.staffCostForPeriod(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 10, 12)))
                .isEqualByComparingTo(expected);
    }

    @Test
    void getStaffCost_ReturnsFinalPayroll() {
        YearMonth month = YearMonth.of(2026, 10);
        when(payrollRepository.countPayrolled(eq("2026-10"), eq(finalPayroll())))
                .thenReturn(10L);
        when(payrollRepository.sumNetSalary(eq("2026-10"), eq(finalPayroll())))
                .thenReturn(new BigDecimal("95000000"));

        StaffCostResponse result = dashboardService.getStaffCost(month);

        assertThat(result.month()).isEqualTo(month);
        assertThat(result.employeeCount()).isEqualTo(10L);
        assertThat(result.totalCost()).isEqualByComparingTo(new BigDecimal("95000000"));
        assertThat(result.estimated()).isFalse();
    }

    @Test
    void getStaffCost_FallsBackToBaseSalary() {
        YearMonth month = YearMonth.of(2026, 9);
        when(payrollRepository.countPayrolled(eq("2026-09"), any())).thenReturn(0L);
        when(employeeRepository.sumActiveBaseSalary(month.atDay(1), month.atEndOfMonth()))
                .thenReturn(new BigDecimal("50000000"));
        when(employeeRepository.countActive(month.atDay(1), month.atEndOfMonth())).thenReturn(10L);

        StaffCostResponse result = dashboardService.getStaffCost(month);

        assertThat(result.month()).isEqualTo(month);
        assertThat(result.employeeCount()).isEqualTo(10L);
        assertThat(result.totalCost()).isEqualByComparingTo(new BigDecimal("50000000"));
        assertThat(result.estimated()).isTrue();
    }

    private static List<PayrollStatus> finalPayroll() {
        return List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);
    }
}
