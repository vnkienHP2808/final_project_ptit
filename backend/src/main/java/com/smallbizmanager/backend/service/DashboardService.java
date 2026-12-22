package com.smallbizmanager.backend.service;

import static com.smallbizmanager.backend.service.DashboardPeriodResolver.previousRange;
import static com.smallbizmanager.backend.service.DashboardPeriodResolver.resolveRange;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
import com.smallbizmanager.backend.enums.ChartGranularity;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.repository.CompanyInfoRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.PurchaseOrderRepository;
import com.smallbizmanager.backend.repository.SupplierRepository;
import com.smallbizmanager.backend.service.DashboardPeriodResolver.DateRange;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class DashboardService {

    public static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static final int DAILY_CHART_MAX_DAYS = 92;   // dài hơn thì biểu đồ gộp theo tháng
    static final int DEFAULT_CHART_DAYS = 7;
    static final int MAX_CHART_DAYS = 31;

    InvoiceRepository invoiceRepository;
    PurchaseOrderRepository purchaseOrderRepository;
    SupplierRepository supplierRepository;
    ProductVariantRepository productVariantRepository;
    DashboardStaffCostService staffCostService;
    CompanyInfoRepository companyInfoRepository;

    // Phương pháp tính thuế GTGT trong hồ sơ thuế của công ty (company_info.vat_method)
    static final String VAT_DIRECT = "DIRECT";

    // Số liệu của một kỳ; dùng cho cả kỳ đang xem lẫn kỳ trước để so sánh
    record PeriodTotals(BigDecimal revenue, BigDecimal cogs, BigDecimal staffCost, long orderCount) {
        BigDecimal profit() {
            return revenue.subtract(cogs).subtract(staffCost);
        }
    }

    // Lợi nhuận = doanh thu - giá vốn - chi phí nhân sự trong kỳ.
    // Chi phí nhân sự tính theo ngày (lương tháng / số ngày của tháng × số ngày trong kỳ),
    // nên ngày nào không bán được gì thì lợi nhuận âm nhẹ — lương thì vẫn phải trả mà.
    // Cache 10 phút cho dashboard load nhanh; sync=true để khi hết hạn cache mà nhiều
    // người F5 cùng lúc thì cũng chỉ 1 request xuống DB. Đọc ở REPEATABLE_READ để các
    // câu query trong cùng một lần tính thấy cùng một snapshot — đơn chốt xen vào
    // giữa chừng không làm lệch số. Khóa cache có cả ngày hôm nay để sang ngày mới
    // thì các kỳ "hôm nay", "tháng trước"... tự tính lại.
    @Cacheable(cacheNames = "dashboard",
            key = "'revenue:' + #period + ':' + #from + ':' + #to + ':'"
                    + " + T(java.time.LocalDate).now(T(com.smallbizmanager.backend.service.DashboardService).ZONE)",
            sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public RevenueSummaryResponse getRevenueSummary(DashboardPeriod period, LocalDate from, LocalDate to) {
        LocalDate today = LocalDate.now(ZONE);
        DateRange range = resolveRange(period, today, from, to);
        DateRange previousRange = previousRange(period, range);

        String vatMethod = vatMethod();
        boolean includeVat = VAT_DIRECT.equals(vatMethod);
        PeriodTotals current = totalsFor(range, includeVat);
        PeriodTotals previous = totalsFor(previousRange, includeVat);

        return new RevenueSummaryResponse(
                period, range.from(), range.to(),
                current.revenue(), current.cogs(), current.staffCost(), current.profit(), current.orderCount(),
                new RevenueSummaryResponse.PreviousPeriodResponse(
                        previousRange.from(), previousRange.to(),
                        previous.revenue(), previous.profit(), previous.orderCount()),
                includeVat, vatMethod);
    }

    // Doanh thu có gồm thuế GTGT hay không đi theo phương pháp kê khai GTGT:
    // - khấu trừ (DEDUCTION): KHÔNG gồm VAT — tiền thuế trên hóa đơn là khoản thu hộ phải nộp lại;
    // - trực tiếp trên doanh thu (DIRECT): CÓ gồm VAT — thuế tính theo tỷ lệ trên tổng doanh thu bán ra;
    // - chưa khai (UNKNOWN) hoặc chưa có hồ sơ công ty: tạm tính như khấu trừ, FE ghi chú để người dùng biết.
    private String vatMethod() {
        return companyInfoRepository.findById(1L)
                .map(company -> company.getVatMethod())
                .orElse("UNKNOWN");
    }

    private PeriodTotals totalsFor(DateRange range, boolean includeVat) {
        Instant from = range.from().atStartOfDay(ZONE).toInstant();
        Instant to = range.to().plusDays(1).atStartOfDay(ZONE).toInstant();
        String completed = InvoiceStatus.COMPLETED.name();
        BigDecimal revenue = orZero(invoiceRepository.sumNetRevenue(from, to, completed, includeVat));
        BigDecimal cogs = orZero(invoiceRepository.sumNetCogs(from, to, completed));
        long orderCount = invoiceRepository.countCompleted(from, to, completed);
        BigDecimal staffCost = staffCostService.costForPeriod(range.from(), range.to());
        return new PeriodTotals(revenue, cogs, staffCost, orderCount);
    }

    // Tồn kho: tổng giá trị theo giá vốn + tổng số biến thể sắp hết và toàn bộ danh sách để FE cuộn.
    @Cacheable(cacheNames = "dashboard", key = "'inventory'", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public InventorySummaryResponse getInventorySummary() {
        BigDecimal totalValue = orZero(productVariantRepository.sumInventoryValue());
        long lowStockCount = productVariantRepository.countLowStockItems();
        List<ProductVariantRepository.LowStockRow> rows =
                productVariantRepository.findLowStockItems(Pageable.unpaged());

        List<InventorySummaryResponse.LowStockItemResponse> items = rows.stream()
                .map(r -> new InventorySummaryResponse.LowStockItemResponse(
                        r.getVariantId(), r.getSku(), r.getVariantName(),
                        r.getProductName(), orZero(r.getStock()), orZero(r.getMinimumStock())))
                .toList();

        return new InventorySummaryResponse(totalValue, lowStockCount, items);
    }

    // Công nợ: bán hàng thu tiền ngay nên dashboard chỉ hiển thị phải trả nhà cung cấp.
    // Phải trả = dư đầu kỳ NCC + phiếu nhập COMPLETED còn nợ. Kèm toàn bộ NCC còn nợ
    // với nợ đầu kỳ / phát sinh / cuối kỳ để đối chiếu song song với tồn kho.
    @Cacheable(cacheNames = "dashboard", key = "'debts'", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public DebtSummaryResponse getDebtSummary() {
        String completed = PurchaseOrderStatus.COMPLETED.name();
        String paid = PaymentStatus.PAID.name();
        LocalDate today = LocalDate.now(ZONE);

        BigDecimal poRemaining = orZero(purchaseOrderRepository.sumRemainingTotal(completed, paid));
        long payableCount = purchaseOrderRepository.countRemaining(completed, paid);
        BigDecimal payableOverdue = orZero(purchaseOrderRepository.sumOverdueRemaining(completed, paid, today));
        BigDecimal totalPayable = poRemaining.add(orZero(supplierRepository.sumOpeningBalanceTotal()));

        Page<SupplierRepository.SupplierDebtSummaryProjection> supplierPage =
                supplierRepository.findTopSuppliersWithDebt(
                        completed, paid, SupplierStatus.ACTIVE.name(),
                        Pageable.unpaged());
        List<SupplierDebtSummaryResponse> topSuppliers = supplierPage.getContent().stream()
                .map(proj -> new SupplierDebtSummaryResponse(
                        proj.getId(),
                        proj.getCode(),
                        proj.getName(),
                        orZero(proj.getTotalDebt()),
                        orZero(proj.getOverdueDebt()),
                        orZero(proj.getOpeningBalance()),
                        orZero(proj.getOrderDebt())))
                .toList();

        return new DebtSummaryResponse(
                totalPayable, payableCount, payableOverdue,
                supplierPage.getTotalElements(), topSuppliers);
    }

    // Biểu đồ doanh thu theo kỳ. Truyền period (kèm from, to nếu CUSTOM) thì đi theo cùng kỳ với thẻ doanh thu,
    // không truyền thì lấy `days` ngày gần nhất (mặc định 7) như trước. Kỳ tới 92 ngày vẽ theo ngày,
    // dài hơn gộp theo tháng. Ngày không có đơn trả về 0 — ngoại lệ 2.1.
    // Lợi nhuận mỗi điểm trừ cả giá vốn lẫn chi phí nhân sự phân bổ theo ngày, cùng công thức với thẻ doanh thu.
    @Cacheable(cacheNames = "dashboard",
            key = "'chart:' + #period + ':' + #from + ':' + #to + ':' + #days + ':'"
                    + " + T(java.time.LocalDate).now(T(com.smallbizmanager.backend.service.DashboardService).ZONE)",
            sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public RevenueChartResponse getRevenueChart(DashboardPeriod period, LocalDate from, LocalDate to, Integer days) {
        LocalDate today = LocalDate.now(ZONE);
        DateRange range;
        if (period != null) {
            range = resolveRange(period, today, from, to);
        } else {
            int safeDays = days == null ? DEFAULT_CHART_DAYS : Math.max(1, Math.min(MAX_CHART_DAYS, days));
            range = new DateRange(today.minusDays(safeDays - 1L), today);
        }
        ChartGranularity granularity = range.days() <= DAILY_CHART_MAX_DAYS ? ChartGranularity.DAY : ChartGranularity.MONTH;

        Instant fromInstant = range.from().atStartOfDay(ZONE).toInstant();
        Instant toInstant = range.to().plusDays(1).atStartOfDay(ZONE).toInstant();
        String vatMethod = vatMethod();
        boolean includeVat = VAT_DIRECT.equals(vatMethod);
        Map<LocalDate, InvoiceRepository.DailyRevenueRow> byDay = invoiceRepository
                .sumRevenueByDay(fromInstant, toInstant, InvoiceStatus.COMPLETED.name(), includeVat)
                .stream()
                .collect(Collectors.toMap(InvoiceRepository.DailyRevenueRow::getDay, r -> r, (a, b) -> a));

        // lương mỗi tháng chỉ truy vấn một lần, dùng chung cho điểm theo ngày và tổng cả kỳ
        Map<YearMonth, BigDecimal> monthlyStaff = staffCostService.monthlyTotals(range.from(), range.to());
        Map<LocalDate, BigDecimal> dailyStaffCost = staffCostService.dailyCost(range.from(), range.to(), monthlyStaff);

        BigDecimal totalRevenue = BigDecimal.ZERO;
        BigDecimal totalCogs = BigDecimal.ZERO;
        long totalOrders = 0;
        for (InvoiceRepository.DailyRevenueRow row : byDay.values()) {
            totalRevenue = totalRevenue.add(orZero(row.getRevenue()));
            totalCogs = totalCogs.add(orZero(row.getCogs()));
            totalOrders += row.getOrderCount() == null ? 0 : row.getOrderCount();
        }

        List<RevenueChartResponse.DailyPointResponse> points = granularity == ChartGranularity.DAY
                ? dailyPoints(range, byDay, dailyStaffCost)
                : monthlyPoints(range, byDay, dailyStaffCost);

        // Tổng cả kỳ dùng đúng hàm của thẻ doanh thu để hai nơi luôn ra cùng một con số
        BigDecimal totalProfit = totalRevenue.subtract(totalCogs)
                .subtract(staffCostService.costForPeriod(range.from(), range.to(), monthlyStaff));

        return new RevenueChartResponse(
                (int) range.days(), granularity, range.from(), range.to(),
                totalRevenue, totalProfit, totalOrders, points, includeVat, vatMethod);
    }

    private List<RevenueChartResponse.DailyPointResponse> dailyPoints(
            DateRange range, Map<LocalDate, InvoiceRepository.DailyRevenueRow> byDay,
            Map<LocalDate, BigDecimal> dailyStaffCost) {
        List<RevenueChartResponse.DailyPointResponse> points = new ArrayList<>();
        for (LocalDate date = range.from(); !date.isAfter(range.to()); date = date.plusDays(1)) {
            InvoiceRepository.DailyRevenueRow row = byDay.get(date);
            BigDecimal revenue = row == null ? BigDecimal.ZERO : orZero(row.getRevenue());
            BigDecimal cogs = row == null ? BigDecimal.ZERO : orZero(row.getCogs());
            long orderCount = row == null || row.getOrderCount() == null ? 0 : row.getOrderCount();
            BigDecimal staffCost = dailyStaffCost.getOrDefault(date, BigDecimal.ZERO);
            points.add(new RevenueChartResponse.DailyPointResponse(
                    date, revenue, profitOf(revenue, cogs, staffCost), orderCount));
        }
        return points;
    }

    // Mỗi tháng nằm trong kỳ là một điểm; tháng đầu/cuối chỉ tính phần ngày thuộc kỳ
    private List<RevenueChartResponse.DailyPointResponse> monthlyPoints(
            DateRange range, Map<LocalDate, InvoiceRepository.DailyRevenueRow> byDay,
            Map<LocalDate, BigDecimal> dailyStaffCost) {
        List<RevenueChartResponse.DailyPointResponse> points = new ArrayList<>();
        YearMonth endMonth = YearMonth.from(range.to());
        for (YearMonth month = YearMonth.from(range.from()); !month.isAfter(endMonth); month = month.plusMonths(1)) {
            LocalDate start = range.from().isAfter(month.atDay(1)) ? range.from() : month.atDay(1);
            LocalDate end = range.to().isBefore(month.atEndOfMonth()) ? range.to() : month.atEndOfMonth();

            BigDecimal revenue = BigDecimal.ZERO;
            BigDecimal cogs = BigDecimal.ZERO;
            BigDecimal staffCost = BigDecimal.ZERO;
            long orderCount = 0;
            for (LocalDate date = start; !date.isAfter(end); date = date.plusDays(1)) {
                InvoiceRepository.DailyRevenueRow row = byDay.get(date);
                if (row != null) {
                    revenue = revenue.add(orZero(row.getRevenue()));
                    cogs = cogs.add(orZero(row.getCogs()));
                    orderCount += row.getOrderCount() == null ? 0 : row.getOrderCount();
                }
                staffCost = staffCost.add(dailyStaffCost.getOrDefault(date, BigDecimal.ZERO));
            }
            points.add(new RevenueChartResponse.DailyPointResponse(
                    start, revenue, profitOf(revenue, cogs, staffCost), orderCount));
        }
        return points;
    }

    private BigDecimal profitOf(BigDecimal revenue, BigDecimal cogs, BigDecimal staffCost) {
        return revenue.subtract(cogs).subtract(staffCost).setScale(2, RoundingMode.HALF_UP);
    }

    // Controller gọi qua đây; logic và cache nằm ở DashboardStaffCostService
    public StaffCostResponse getStaffCost(YearMonth month) {
        return staffCostService.getStaffCost(month);
    }

    // Xóa cache dashboard để số liệu tính lại từ DB (nút refresh của FE — ngoại lệ 4.1)
    @CacheEvict(cacheNames = "dashboard", allEntries = true)
    public void refreshCache() {
        log.info("Đã xóa cache dashboard theo yêu cầu");
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}