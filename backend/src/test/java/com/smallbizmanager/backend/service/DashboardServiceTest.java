package com.smallbizmanager.backend.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.domain.Page;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
import com.smallbizmanager.backend.enums.ChartGranularity;
import com.smallbizmanager.backend.entity.CompanyInfo;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;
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
    DashboardStaffCostService staffCostService;
    @Mock
    CompanyInfoRepository companyInfoRepository;

    @InjectMocks
    DashboardService dashboardService;

    @Test
    void getRevenueSummary_ProfitEqualsRevenueMinusCogsMinusStaffCost() {
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED"), anyBoolean()))
                .thenReturn(new BigDecimal("1000"));
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED")))
                .thenReturn(new BigDecimal("400"));
        when(invoiceRepository.countCompleted(any(), any(), eq("COMPLETED")))
                .thenReturn(5L);
        when(staffCostService.costForPeriod(any(), any())).thenReturn(new BigDecimal("100"));

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY, null, null);

        assertThat(result.staffCost()).isEqualByComparingTo("100");
        assertThat(result.profit()).isEqualByComparingTo("500");
        assertThat(result.orderCount()).isEqualTo(5L);
        assertThat(result.previous()).isNotNull();
        assertThat(result.previous().revenue()).isEqualByComparingTo("1000");
        assertThat(result.previous().profit()).isEqualByComparingTo("500");
    }

    @Test
    void getRevenueSummary_PreviousPeriodUsesSameElapsedRangeForThisMonth() {
        LocalDate today = LocalDate.now(DashboardService.ZONE);
        YearMonth previousMonth = YearMonth.from(today).minusMonths(1);
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED"), anyBoolean()))
                .thenReturn(BigDecimal.ZERO);
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED")))
                .thenReturn(BigDecimal.ZERO);
        when(invoiceRepository.countCompleted(any(), any(), eq("COMPLETED")))
                .thenReturn(0L);
        when(staffCostService.costForPeriod(any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.THIS_MONTH, null, null);

        assertThat(result.fromDate()).isEqualTo(today.withDayOfMonth(1));
        assertThat(result.toDate()).isEqualTo(today);
        assertThat(result.previous().fromDate()).isEqualTo(previousMonth.atDay(1));
        assertThat(result.previous().toDate()).isEqualTo(today.minusMonths(1));
    }

    @Test
    void getRevenueSummary_UsesCustomRange() {
        LocalDate today = LocalDate.now(DashboardService.ZONE);
        LocalDate from = today.minusDays(29);
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED"), anyBoolean()))
                .thenReturn(BigDecimal.ZERO);
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED")))
                .thenReturn(BigDecimal.ZERO);
        when(invoiceRepository.countCompleted(any(), any(), eq("COMPLETED")))
                .thenReturn(0L);
        when(staffCostService.costForPeriod(any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.CUSTOM, from, today);

        assertThat(result.fromDate()).isEqualTo(from);
        assertThat(result.toDate()).isEqualTo(today);
        assertThat(result.previous().fromDate()).isEqualTo(today.minusDays(59));
        assertThat(result.previous().toDate()).isEqualTo(today.minusDays(30));
    }

    @Test
    void getRevenueChart_DailyGranularityIncludesStaffCostAndTotals() {
        LocalDate today = LocalDate.now(DashboardService.ZONE);
        YearMonth month = YearMonth.from(today);
        InvoiceRepository.DailyRevenueRow row = revenueRow(today, "1000", "400", 2L);
        when(invoiceRepository.sumRevenueByDay(any(), any(), eq("COMPLETED"), anyBoolean()))
                .thenReturn(List.of(row));
        when(staffCostService.monthlyTotals(any(), any()))
                .thenReturn(Map.of(month, new BigDecimal("31000000")));
        when(staffCostService.dailyCost(any(), any(), any()))
                .thenReturn(Map.of(today, new BigDecimal("1000000")));
        when(staffCostService.costForPeriod(any(), any(), any()))
                .thenReturn(new BigDecimal("1000000"));

        RevenueChartResponse result = dashboardService.getRevenueChart(DashboardPeriod.TODAY, null, null, null);

        assertThat(result.days()).isEqualTo(1);
        assertThat(result.granularity()).isEqualTo(ChartGranularity.DAY);
        assertThat(result.fromDate()).isEqualTo(today);
        assertThat(result.toDate()).isEqualTo(today);
        assertThat(result.totalRevenue()).isEqualByComparingTo("1000");
        assertThat(result.totalProfit()).isEqualByComparingTo("-999400");
        assertThat(result.totalOrders()).isEqualTo(2L);
        assertThat(result.points()).hasSize(1);
        assertThat(result.points().get(0).profit()).isEqualByComparingTo("-999400");
    }

    @Test
    void getRevenueChart_SwitchesToMonthlyGranularityForLongRange() {
        LocalDate today = LocalDate.now(DashboardService.ZONE);
        LocalDate from = today.minusDays(100);
        when(invoiceRepository.sumRevenueByDay(any(), any(), eq("COMPLETED"), anyBoolean()))
                .thenReturn(List.of());
        when(staffCostService.monthlyTotals(any(), any())).thenReturn(Map.of());
        when(staffCostService.dailyCost(any(), any(), any())).thenReturn(Map.of());
        when(staffCostService.costForPeriod(any(), any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueChartResponse result = dashboardService.getRevenueChart(DashboardPeriod.CUSTOM, from, today, null);

        assertThat(result.days()).isEqualTo(101);
        assertThat(result.granularity()).isEqualTo(ChartGranularity.MONTH);
        assertThat(result.fromDate()).isEqualTo(from);
        assertThat(result.toDate()).isEqualTo(today);
        assertThat(result.points()).isNotEmpty();
        assertThat(result.points().get(0).revenue()).isEqualByComparingTo(BigDecimal.ZERO);
    }

    @Test
    void getRevenueChart_FallsBackToDaysWhenPeriodMissing() {
        LocalDate today = LocalDate.now(DashboardService.ZONE);
        when(invoiceRepository.sumRevenueByDay(any(), any(), eq("COMPLETED"), anyBoolean()))
                .thenReturn(List.of());
        when(staffCostService.monthlyTotals(any(), any())).thenReturn(Map.of());
        when(staffCostService.dailyCost(any(), any(), any())).thenReturn(Map.of());
        when(staffCostService.costForPeriod(any(), any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueChartResponse result = dashboardService.getRevenueChart(null, null, null, 3);

        assertThat(result.days()).isEqualTo(3);
        assertThat(result.granularity()).isEqualTo(ChartGranularity.DAY);
        assertThat(result.fromDate()).isEqualTo(today.minusDays(2));
        assertThat(result.toDate()).isEqualTo(today);
        assertThat(result.points()).hasSize(3);
    }

    private void companyVatMethod(String vatMethod) {
        CompanyInfo company = new CompanyInfo();
        company.setVatMethod(vatMethod);
        when(companyInfoRepository.findById(1L)).thenReturn(Optional.of(company));
    }

    @Test
    void getRevenueSummary_DeductionMethodExcludesVat() {
        companyVatMethod("DEDUCTION");
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED"), eq(false)))
                .thenReturn(new BigDecimal("1000"));
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED"))).thenReturn(BigDecimal.ZERO);
        when(staffCostService.costForPeriod(any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY, null, null);

        assertThat(result.revenueIncludesVat()).isFalse();
        assertThat(result.vatMethod()).isEqualTo("DEDUCTION");
        assertThat(result.revenue()).isEqualByComparingTo("1000");
    }

    @Test
    void getRevenueSummary_DirectMethodIncludesVat() {
        companyVatMethod("DIRECT");
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED"), eq(true)))
                .thenReturn(new BigDecimal("1080"));
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED"))).thenReturn(BigDecimal.ZERO);
        when(staffCostService.costForPeriod(any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY, null, null);

        assertThat(result.revenueIncludesVat()).isTrue();
        assertThat(result.vatMethod()).isEqualTo("DIRECT");
        assertThat(result.revenue()).isEqualByComparingTo("1080");
    }

    @Test
    void getRevenueSummary_NoCompanyProfileExcludesVat() {
        when(invoiceRepository.sumNetRevenue(any(), any(), eq("COMPLETED"), eq(false)))
                .thenReturn(BigDecimal.ZERO);
        when(invoiceRepository.sumNetCogs(any(), any(), eq("COMPLETED"))).thenReturn(BigDecimal.ZERO);
        when(staffCostService.costForPeriod(any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueSummaryResponse result = dashboardService.getRevenueSummary(DashboardPeriod.TODAY, null, null);

        assertThat(result.revenueIncludesVat()).isFalse();
        assertThat(result.vatMethod()).isEqualTo("UNKNOWN");
    }

    @Test
    void getRevenueChart_DirectMethodAsksRevenueWithVat() {
        companyVatMethod("DIRECT");
        when(invoiceRepository.sumRevenueByDay(any(), any(), eq("COMPLETED"), eq(true))).thenReturn(List.of());
        when(staffCostService.monthlyTotals(any(), any())).thenReturn(Map.of());
        when(staffCostService.dailyCost(any(), any(), any())).thenReturn(Map.of());
        when(staffCostService.costForPeriod(any(), any(), any())).thenReturn(BigDecimal.ZERO);

        RevenueChartResponse result = dashboardService.getRevenueChart(DashboardPeriod.TODAY, null, null, null);

        verify(invoiceRepository).sumRevenueByDay(any(), any(), eq("COMPLETED"), eq(true));
        assertThat(result.revenueIncludesVat()).isTrue();
        assertThat(result.vatMethod()).isEqualTo("DIRECT");
    }

    @Test
    void getStaffCost_DelegatesToStaffCostService() {
        YearMonth month = YearMonth.of(2026, 10);
        StaffCostResponse expected = new StaffCostResponse(month, 10L, new BigDecimal("95000000"), false);
        when(staffCostService.getStaffCost(month)).thenReturn(expected);

        assertThat(dashboardService.getStaffCost(month)).isSameAs(expected);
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

    private static InvoiceRepository.DailyRevenueRow revenueRow(
            LocalDate day, String revenue, String cogs, Long orderCount) {
        InvoiceRepository.DailyRevenueRow row = mock(InvoiceRepository.DailyRevenueRow.class);
        when(row.getDay()).thenReturn(day);
        when(row.getRevenue()).thenReturn(new BigDecimal(revenue));
        when(row.getCogs()).thenReturn(new BigDecimal(cogs));
        when(row.getOrderCount()).thenReturn(orderCount);
        return row;
    }
}
