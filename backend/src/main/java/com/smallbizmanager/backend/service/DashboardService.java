package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DayOfWeek;
import java.time.Instant;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.data.domain.PageRequest;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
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

    public static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    static int LOW_STOCK_LIMIT = 10;
    static List<PayrollStatus> FINAL_PAYROLL = List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);

    InvoiceRepository invoiceRepository;
    PurchaseOrderRepository purchaseOrderRepository;
    SupplierRepository supplierRepository;
    ProductVariantRepository productVariantRepository;
    EmployeeRepository employeeRepository;
    PayrollRepository payrollRepository;

    // Ngày bắt đầu kỳ (UC20 bước 3: Hôm nay / Tuần từ thứ 2 / Tháng từ mùng 1 / Quý / Năm)
    static LocalDate resolveFromDate(DashboardPeriod period, LocalDate today) {
        return switch (period) {
            case TODAY -> today;
            case THIS_WEEK -> today.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
            case THIS_MONTH -> today.withDayOfMonth(1);
            case THIS_QUARTER ->
                LocalDate.of(today.getYear(), today.getMonth().firstMonthOfQuarter(), 1);
            case THIS_YEAR -> LocalDate.of(today.getYear(), 1, 1);
        };
    }

    // Doanh thu + lợi nhuận theo kỳ (lợi nhuận = doanh thu - giá vốn - chi phí nhân sự)
    // Kết quả được cache để truy vấn chậm không phải tính lại (ngoại lệ 4.2).
    // sync = true: chống cache stampede — nhiều request cùng lúc khi cache hết hạn
    // chỉ 1 request xuống DB. REPEATABLE_READ: các query trong cùng 1 lần tính
    // thấy cùng 1 snapshot, hóa đơn chốt xen giữa chừng không làm lệch số.
    @Cacheable(cacheNames = "dashboard", key = "'revenue:' + #period", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public RevenueSummaryResponse getRevenueSummary(DashboardPeriod period) {
        LocalDate today = LocalDate.now(ZONE);
        LocalDate fromDate = resolveFromDate(period, today);
        Instant from = fromDate.atStartOfDay(ZONE).toInstant();
        Instant to = today.plusDays(1).atStartOfDay(ZONE).toInstant();
        String completed = InvoiceStatus.COMPLETED.name();
        BigDecimal revenue = nz(invoiceRepository.sumNetRevenue(from, to, completed));
        BigDecimal cogs = nz(invoiceRepository.sumNetCogs(from, to, completed));
        long orderCount = invoiceRepository.countCompleted(from, to, completed);
        BigDecimal staffCost = staffCostForPeriod(fromDate, today);
        BigDecimal profit = revenue.subtract(cogs).subtract(staffCost);

        return new RevenueSummaryResponse(period, fromDate, today, revenue, cogs, staffCost, profit, orderCount);
    }

    // Tồn kho: tổng giá trị theo giá vốn + top biến thể sắp hết
    @Cacheable(cacheNames = "dashboard", key = "'inventory'", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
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
    @Cacheable(cacheNames = "dashboard", key = "'debts'", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public DebtSummaryResponse getDebtSummary() {
        String completed = InvoiceStatus.COMPLETED.name();
        String paid = PaymentStatus.PAID.name();
        LocalDate today = LocalDate.now(ZONE);

        BigDecimal totalReceivable = nz(invoiceRepository.sumReceivableTotal(
                InvoiceType.SALE.name(), completed, paid));
        long receivableCount = invoiceRepository.countReceivable(
                InvoiceType.SALE.name(), completed, paid);

        BigDecimal poRemaining = nz(purchaseOrderRepository.sumRemainingTotal(
                PurchaseOrderStatus.COMPLETED.name(), paid));
        long payableCount = purchaseOrderRepository.countRemaining(
                PurchaseOrderStatus.COMPLETED.name(), paid);
        BigDecimal payableOverdue = nz(purchaseOrderRepository.sumOverdueRemaining(
                PurchaseOrderStatus.COMPLETED.name(), paid, today));
        BigDecimal totalPayable = poRemaining.add(nz(supplierRepository.sumOpeningBalanceTotal()));

        return new DebtSummaryResponse(totalReceivable, receivableCount, totalPayable, payableCount, payableOverdue);
    }

    // Biểu đồ doanh thu N ngày gần nhất (mặc định 7, ngày không có đơn trả về 0 — ngoại lệ 2.1)
    @Cacheable(cacheNames = "dashboard", key = "'chart:' + #days", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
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

    // Chi phí nhân sự: tổng lương thực nhận của tháng đã chốt lương,
    // chưa chốt thì tạm tính bằng tổng lương cơ bản (ngoại lệ 2.1: luôn có số để hiển thị)
    // Phần TẠM TÍNH tự hết hiệu lực khi UC "Tính lương" triển khai
    // (ghi APPROVED/PAID vào payrolls) — dashboard ưu tiên số chốt.
    @Cacheable(cacheNames = "dashboard", key = "'staff:' + #month", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public StaffCostResponse getStaffCost(YearMonth month) {
        // TODO(uc-tinh-luong): fallback tam tinh ben duoi chi de hien thi khi chua co bang luong.
        // Khi UC Tinh luong xong, giu nguyen uutien payroll; co the xoa fallback neu muon bat buoc chot luong.
        long payrolled = payrollRepository.countPayrolled(month.toString(), FINAL_PAYROLL);
        if (payrolled > 0) {
            BigDecimal total = nz(payrollRepository.sumNetSalary(month.toString(), FINAL_PAYROLL));
            return new StaffCostResponse(month, payrolled, total, false);
        }
        LocalDate firstDay = month.atDay(1);
        LocalDate lastDay = month.atEndOfMonth();
        BigDecimal total = nz(employeeRepository.sumActiveBaseSalary(firstDay, lastDay));
        long count = employeeRepository.countActive(firstDay, lastDay);
        return new StaffCostResponse(month, count, total, true);
    }

    // Quy đổi chi phí nhân sự cho cả kỳ: chỉ tính phần giao với tháng hiện tại
    // (tháng cũ chưa có lịch sử lương lưu lại nên không ngoại suy; ngoại lệ 4.2: tránh truy vấn nặng)
    // Nguồn số tháng hiện tại: lương đã chốt (UC "Tính lương"), chưa có thì TẠM TÍNH
    // theo lương cơ bản — contract ở entity Payroll.
    BigDecimal staffCostForPeriod(LocalDate fromDate, LocalDate today) {
        YearMonth month = YearMonth.from(today);
        // TODO(uc-tinh-luong): hien chi tinh phan giao voi thang hien tai vi chua co lich su luong.
        // Khi co lich su payroll theo thang, mo rong tinh tung thang trong ky thay vi quy doi 1 thang.
        LocalDate overlapStart = fromDate.isAfter(month.atDay(1)) ? fromDate : month.atDay(1);
        if (overlapStart.isAfter(today)) {
            return BigDecimal.ZERO;
        }
        long payrolled = payrollRepository.countPayrolled(month.toString(), FINAL_PAYROLL);
        BigDecimal monthlyTotal = payrolled > 0
                ? nz(payrollRepository.sumNetSalary(month.toString(), FINAL_PAYROLL))
                : nz(employeeRepository.sumActiveBaseSalary(month.atDay(1), month.atEndOfMonth()));
        if (monthlyTotal.signum() == 0) {
            return BigDecimal.ZERO;
        }
        long periodDays = ChronoUnit.DAYS.between(overlapStart, today) + 1;
        return monthlyTotal.multiply(BigDecimal.valueOf(periodDays))
                .divide(BigDecimal.valueOf(month.lengthOfMonth()), 2, RoundingMode.HALF_UP);
    }

    // Xóa cache dashboard để số liệu tính lại từ DB (nút refresh của FE — ngoại lệ 4.1)
    @CacheEvict(cacheNames = "dashboard", allEntries = true)
    public void refreshCache() {
        log.info("Đã xóa cache dashboard theo yêu cầu");
    }

    private BigDecimal nz(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
