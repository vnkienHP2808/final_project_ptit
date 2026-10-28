package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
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
import org.springframework.data.domain.Page;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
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

    // Giả lập 1 dòng lương: lương tháng, ngày vào, ngày nghỉ (null = còn làm)
    private static EmployeeRepository.ActiveSalaryRow salaryRow(String base, LocalDate start, LocalDate end) {
        EmployeeRepository.ActiveSalaryRow row = mock(EmployeeRepository.ActiveSalaryRow.class);
        when(row.getBaseSalary()).thenReturn(new BigDecimal(base));
        when(row.getStartDate()).thenReturn(start);
        when(row.getEndDate()).thenReturn(end);
        return row;
    }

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
        YearMonth month = YearMonth.now(DashboardService.ZONE);
        List<EmployeeRepository.ActiveSalaryRow> rows =
                List.of(salaryRow("30000000", month.atDay(1), null));
        when(employeeRepository.findActiveSalaries(eq(month.atDay(1)), eq(month.atEndOfMonth())))
                .thenReturn(rows);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY);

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
        YearMonth month = YearMonth.now(DashboardService.ZONE);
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
        verify(employeeRepository, never()).findActiveSalaries(any(), any());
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
        when(employeeRepository.findActiveSalaries(any(), any())).thenReturn(List.of());

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.THIS_MONTH);

        assertThat(result.staffCost()).isEqualByComparingTo(BigDecimal.ZERO);
        assertThat(result.profit()).isEqualByComparingTo(new BigDecimal("300"));
    }

    @Test
    void staffCostForPeriod_ProratesByDaysInMonth() {
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        List<EmployeeRepository.ActiveSalaryRow> rows =
                List.of(salaryRow("31000000", LocalDate.of(2026, 10, 1), null));
        when(employeeRepository.findActiveSalaries(
                eq(LocalDate.of(2026, 10, 1)), eq(LocalDate.of(2026, 10, 31))))
                .thenReturn(rows);

        LocalDate today = LocalDate.of(2026, 10, 12);
        LocalDate fromDate = LocalDate.of(2026, 10, 1);
        long periodDays = ChronoUnit.DAYS.between(fromDate, today) + 1; // 12 ngày

        BigDecimal expected = new BigDecimal("31000000")
                .multiply(BigDecimal.valueOf(periodDays))
                .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP);

        assertThat(dashboardService.staffCostForPeriod(fromDate, today)).isEqualByComparingTo(expected);
    }

    @Test
    void staffCostForPeriod_OnlyCountsMonthsWithCost() {
        when(payrollRepository.countPayrolled(any(), any())).thenReturn(0L);
        when(payrollRepository.countPayrolled(eq("2026-10"), any())).thenReturn(2L);
        when(payrollRepository.sumNetSalary(eq("2026-10"), any()))
                .thenReturn(new BigDecimal("31000000"));

        // Kỳ năm: tháng 1-9 chưa có lương -> 0; tháng 10 chỉ tính 12 ngày giao với kỳ.
        BigDecimal expected = new BigDecimal("31000000")
                .multiply(BigDecimal.valueOf(12))
                .divide(BigDecimal.valueOf(31), 2, RoundingMode.HALF_UP);

        assertThat(dashboardService.staffCostForPeriod(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 10, 12)))
                .isEqualByComparingTo(expected);
    }

    @Test
    void staffCostForPeriod_SumsPayrollAcrossMonths() {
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

        assertThat(dashboardService.staffCostForPeriod(LocalDate.of(2026, 9, 1), LocalDate.of(2026, 10, 12)))
                .isEqualByComparingTo(expected);
    }

    @Test
    void estimateMonthlyBaseSalary_ProratesPartialMonth() {
        // Tháng 9/2026 (30 ngày): 1 người làm cả tháng 12M, 1 người vào 15/09 lương 8M,
        // 1 người nghỉ 20/09 lương 10M -> 12M + 8M×16/30 + 10M×20/30 = 22933333.34
        YearMonth month = YearMonth.of(2026, 9);
        List<EmployeeRepository.ActiveSalaryRow> rows = List.of(
                salaryRow("12000000", LocalDate.of(2025, 1, 1), null),
                salaryRow("8000000", LocalDate.of(2026, 9, 15), null),
                salaryRow("10000000", LocalDate.of(2025, 6, 1), LocalDate.of(2026, 9, 20)));
        when(employeeRepository.findActiveSalaries(month.atDay(1), month.atEndOfMonth()))
                .thenReturn(rows);

        assertThat(dashboardService.estimateMonthlyBaseSalary(month.atDay(1), month.atEndOfMonth()))
                .isEqualByComparingTo(new BigDecimal("22933333.34"));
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
        // Tháng 9 chưa chốt lương -> tạm tính theo ngày công thực tế (như test prorate trên)
        YearMonth month = YearMonth.of(2026, 9);
        when(payrollRepository.countPayrolled(eq("2026-09"), any())).thenReturn(0L);
        List<EmployeeRepository.ActiveSalaryRow> rows = List.of(
                salaryRow("12000000", LocalDate.of(2025, 1, 1), null),
                salaryRow("8000000", LocalDate.of(2026, 9, 15), null),
                salaryRow("10000000", LocalDate.of(2025, 6, 1), LocalDate.of(2026, 9, 20)));
        when(employeeRepository.findActiveSalaries(month.atDay(1), month.atEndOfMonth()))
                .thenReturn(rows);
        when(employeeRepository.countActive(month.atDay(1), month.atEndOfMonth())).thenReturn(3L);

        StaffCostResponse result = dashboardService.getStaffCost(month);

        assertThat(result.month()).isEqualTo(month);
        assertThat(result.employeeCount()).isEqualTo(3L);
        assertThat(result.totalCost()).isEqualByComparingTo(new BigDecimal("22933333.34"));
        assertThat(result.estimated()).isTrue();
    }

    @Test
    void getInventorySummary_ReturnsTotalLowStockCountAndTopItems() {
        when(productVariantRepository.sumInventoryValue()).thenReturn(new BigDecimal("5000000"));
        when(productVariantRepository.countLowStockItems()).thenReturn(25L);

        ProductVariantRepository.LowStockRow row = mock(ProductVariantRepository.LowStockRow.class);
        when(row.getVariantId()).thenReturn(1L);
        when(row.getSku()).thenReturn("SP-01-DO");
        when(row.getVariantName()).thenReturn("Đỏ");
        when(row.getProductName()).thenReturn("Áo");
        when(row.getStock()).thenReturn(new BigDecimal("2"));
        when(row.getMinimumStock()).thenReturn(new BigDecimal("5"));
        when(productVariantRepository.findLowStockItems(any())).thenReturn(List.of(row));

        InventorySummaryResponse result = dashboardService.getInventorySummary();

        assertThat(result.totalValue()).isEqualByComparingTo(new BigDecimal("5000000"));
        assertThat(result.lowStockCount()).isEqualTo(25L);
        assertThat(result.lowStockItems()).hasSize(1);
        assertThat(result.lowStockItems().get(0).stock()).isEqualByComparingTo(new BigDecimal("2"));
    }

    @Test
    void getDebtSummary_OnlyCountsSupplierPayable() {
        when(purchaseOrderRepository.sumRemainingTotal(eq("COMPLETED"), eq("PAID")))
                .thenReturn(new BigDecimal("5000000"));
        when(purchaseOrderRepository.countRemaining(eq("COMPLETED"), eq("PAID"))).thenReturn(2L);
        when(purchaseOrderRepository.sumOverdueRemaining(eq("COMPLETED"), eq("PAID"), any()))
                .thenReturn(new BigDecimal("1000000"));
        when(supplierRepository.sumOpeningBalanceTotal()).thenReturn(new BigDecimal("3000000"));

        SupplierRepository.SupplierDebtSummaryProjection supplier =
                mock(SupplierRepository.SupplierDebtSummaryProjection.class);
        when(supplier.getId()).thenReturn(11L);
        when(supplier.getCode()).thenReturn("NCC-01");
        when(supplier.getName()).thenReturn("Nhà cung cấp A");
        when(supplier.getTotalDebt()).thenReturn(new BigDecimal("3000000"));
        when(supplier.getOverdueDebt()).thenReturn(new BigDecimal("1000000"));
        when(supplier.getOpeningBalance()).thenReturn(new BigDecimal("1000000"));
        when(supplier.getOrderDebt()).thenReturn(new BigDecimal("2000000"));
        @SuppressWarnings("unchecked")
        Page<SupplierRepository.SupplierDebtSummaryProjection> supplierPage = mock(Page.class);
        when(supplierPage.getContent()).thenReturn(List.of(supplier));
        when(supplierPage.getTotalElements()).thenReturn(3L);
        when(supplierRepository.findTopSuppliersWithDebt(
                eq("COMPLETED"), eq("PAID"), eq("ACTIVE"), any()))
                .thenReturn(supplierPage);

        DebtSummaryResponse result = dashboardService.getDebtSummary();

        assertThat(result.totalPayable()).isEqualByComparingTo(new BigDecimal("8000000"));
        assertThat(result.payableCount()).isEqualTo(2L);
        assertThat(result.payableOverdue()).isEqualByComparingTo(new BigDecimal("1000000"));
        assertThat(result.supplierCount()).isEqualTo(3L);
        assertThat(result.topSuppliers()).hasSize(1);

        SupplierDebtSummaryResponse top = result.topSuppliers().get(0);
        assertThat(top.code()).isEqualTo("NCC-01");
        assertThat(top.openingBalance()).isEqualByComparingTo(new BigDecimal("1000000"));
        assertThat(top.orderDebt()).isEqualByComparingTo(new BigDecimal("2000000"));
        assertThat(top.totalDebt()).isEqualByComparingTo(new BigDecimal("3000000"));
    }

    private static List<PayrollStatus> finalPayroll() {
        return List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);
    }
}
