package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.SupplierRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class DashboardService {

    static ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static int LOW_STOCK_LIMIT = 10;

    InvoiceRepository invoiceRepository;
    PurchaseOrderRepository purchaseOrderRepository;
    SupplierRepository supplierRepository;
    ProductVariantRepository productVariantRepository;

    // Doanh thu + lợi nhuận theo kỳ (TODAY / THIS_WEEK từ thứ 2 / THIS_MONTH từ mùng 1)
    @Transactional(readOnly = true)
    public RevenueSummaryResponse getRevenueSummary(DashboardPeriod period) {
        LocalDate today = LocalDate.now(ZONE);
        LocalDate fromDate = switch (period) {
            case TODAY -> today;
            case THIS_WEEK -> today.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
            case THIS_MONTH -> today.withDayOfMonth(1);
        };
        Instant from = fromDate.atStartOfDay(ZONE).toInstant();
        Instant to = today.plusDays(1).atStartOfDay(ZONE).toInstant();
        BigDecimal revenue = nz(invoiceRepository.sumNetRevenue(from, to, InvoiceStatus.COMPLETED));
        BigDecimal cogs = nz(invoiceRepository.sumNetCogs(from, to, InvoiceStatus.COMPLETED));
        long orderCount = invoiceRepository.countCompleted(from, to, InvoiceStatus.COMPLETED);

        return new RevenueSummaryResponse(period, fromDate, today, revenue, cogs, revenue.subtract(cogs), orderCount);
    }

    // Tồn kho: tổng giá trị theo giá vốn + top biến thể sắp hết
    @Transactional(readOnly = true)
    public InventorySummaryResponse getInventorySummary() {
        BigDecimal totalValue = nz(productVariantRepository.sumInventoryValue());
        List<ProductVariantRepository.LowStockRow> rows =
                productVariantRepository.findLowStockItems(PageRequest.of(0, LOW_STOCK_LIMIT));

        List<InventorySummaryResponse.LowStockItemResponse> items = rows.stream()
                .map(r -> new InventorySummaryResponse.LowStockItemResponse(
                        r.getVariantId(), r.getSku(), r.getVariantName(),
                        r.getProductName(), nz(r.getStock()), nz(r.getMinimumStock())))
                .toList();

        return new InventorySummaryResponse(totalValue, items.size(), items);
    }

    // Công nợ: phải thu (hóa đơn SALE COMPLETED còn nợ) + phải trả (dư đầu kỳ NCC + phiếu nhập COMPLETED còn nợ)
    @Transactional(readOnly = true)
    public DebtSummaryResponse getDebtSummary() {
        String completed = InvoiceStatus.COMPLETED.name();
        String paid = PaymentStatus.PAID.name();

        BigDecimal totalReceivable = nz(invoiceRepository.sumReceivableTotal(
                InvoiceType.SALE.name(), completed, paid));
        long receivableCount = invoiceRepository.countReceivable(
                InvoiceType.SALE.name(), completed, paid);

        BigDecimal poRemaining = nz(purchaseOrderRepository.sumRemainingTotal(
                PurchaseOrderStatus.COMPLETED.name(), paid));
        long payableCount = purchaseOrderRepository.countRemaining(
                PurchaseOrderStatus.COMPLETED.name(), paid);
        BigDecimal payableOverdue = nz(purchaseOrderRepository.sumOverdueRemaining(
                PurchaseOrderStatus.COMPLETED.name(), paid));
        BigDecimal totalPayable = poRemaining.add(nz(supplierRepository.sumOpeningBalanceTotal()));

        return new DebtSummaryResponse(totalReceivable, receivableCount, totalPayable, payableCount, payableOverdue);
    }

    // Biểu đồ doanh thu N ngày gần nhất (mặc định 7)
    @Transactional(readOnly = true)
    public RevenueChartResponse getRevenueChart(int days) {
        LocalDate today = LocalDate.now(ZONE);
        LocalDate fromDate = today.minusDays(days - 1);
        Instant from = fromDate.atStartOfDay(ZONE).toInstant();
        Instant to = today.plusDays(1).atStartOfDay(ZONE).toInstant();

        Map<LocalDate, InvoiceRepository.DailyRevenueRow> byDay = invoiceRepository
                .sumRevenueByDay(from, to, InvoiceStatus.COMPLETED.name())
                .stream()
                .collect(Collectors.toMap(InvoiceRepository.DailyRevenueRow::getDay, r -> r, (a, b) -> a));

        List<RevenueChartResponse.DailyPointResponse> points = new ArrayList<>(days);
        for (int i = 0; i < days; i++) {
            LocalDate date = fromDate.plusDays(i);
            InvoiceRepository.DailyRevenueRow row = byDay.get(date);
            BigDecimal revenue = row == null ? BigDecimal.ZERO : nz(row.getRevenue());
            BigDecimal cogs = row == null ? BigDecimal.ZERO : nz(row.getCogs());
            long orderCount = row == null || row.getOrderCount() == null ? 0 : row.getOrderCount();
            points.add(new RevenueChartResponse.DailyPointResponse(date, revenue, revenue.subtract(cogs), orderCount));
        }

        return new RevenueChartResponse(days, points);
    }

    private BigDecimal nz(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
