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
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.DebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.InventorySummaryResponse;
import com.smallbizmanager.backend.dto.response.RevenueChartResponse;
import com.smallbizmanager.backend.dto.response.RevenueSummaryResponse;
import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
import com.smallbizmanager.backend.enums.DashboardPeriod;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.SupplierStatus;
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
    static final int LOW_STOCK_LIMIT = 10;
    static final int TOP_SUPPLIER_LIMIT = 5;
    static final List<PayrollStatus> FINAL_PAYROLL = List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);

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

    // Lợi nhuận = doanh thu - giá vốn - chi phí nhân sự trong kỳ.
    // Chi phí nhân sự tính theo ngày (lương tháng / số ngày của tháng × số ngày trong kỳ),
    // nên ngày nào không bán được gì thì lợi nhuận âm nhẹ — lương thì vẫn phải trả mà.
    // Cache 10 phút cho dashboard load nhanh; sync=true để khi hết hạn cache mà nhiều
    // người F5 cùng lúc thì cũng chỉ 1 request xuống DB. Đọc ở REPEATABLE_READ để các
    // câu query trong cùng một lần tính thấy cùng một snapshot — đơn chốt xen vào
    // giữa chừng không làm lệch số.
    @Cacheable(cacheNames = "dashboard", key = "'revenue:' + #period", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public RevenueSummaryResponse getRevenueSummary(DashboardPeriod period) {
        LocalDate today = LocalDate.now(ZONE);
        LocalDate fromDate = resolveFromDate(period, today);
        Instant from = fromDate.atStartOfDay(ZONE).toInstant();
        Instant to = today.plusDays(1).atStartOfDay(ZONE).toInstant();
        String completed = InvoiceStatus.COMPLETED.name();
        BigDecimal revenue = orZero(invoiceRepository.sumNetRevenue(from, to, completed));
        BigDecimal cogs = orZero(invoiceRepository.sumNetCogs(from, to, completed));
        long orderCount = invoiceRepository.countCompleted(from, to, completed);
        BigDecimal staffCost = staffCostForPeriod(fromDate, today);
        BigDecimal profit = revenue.subtract(cogs).subtract(staffCost);

        return new RevenueSummaryResponse(period, fromDate, today, revenue, cogs, staffCost, profit, orderCount);
    }

    // Tồn kho: tổng giá trị theo giá vốn + tổng số biến thể sắp hết và top 10 hiển thị.
    @Cacheable(cacheNames = "dashboard", key = "'inventory'", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public InventorySummaryResponse getInventorySummary() {
        BigDecimal totalValue = orZero(productVariantRepository.sumInventoryValue());
        long lowStockCount = productVariantRepository.countLowStockItems();
        List<ProductVariantRepository.LowStockRow> rows =
                productVariantRepository.findLowStockItems(PageRequest.of(0, LOW_STOCK_LIMIT));

        List<InventorySummaryResponse.LowStockItemResponse> items = rows.stream()
                .map(r -> new InventorySummaryResponse.LowStockItemResponse(
                        r.getVariantId(), r.getSku(), r.getVariantName(),
                        r.getProductName(), orZero(r.getStock()), orZero(r.getMinimumStock())))
                .toList();

        return new InventorySummaryResponse(totalValue, lowStockCount, items);
    }

    // Công nợ: bán hàng thu tiền ngay nên dashboard chỉ hiển thị phải trả nhà cung cấp.
    // Phải trả = dư đầu kỳ NCC + phiếu nhập COMPLETED còn nợ. Kèm top NCC còn nợ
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
                        PageRequest.of(0, TOP_SUPPLIER_LIMIT));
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

    // Biểu đồ doanh thu N ngày gần nhất (mặc định 7, ngày không có đơn trả về 0 — ngoại lệ 2.1)
    @Cacheable(cacheNames = "dashboard", key = "'chart:' + #days", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public RevenueChartResponse getRevenueChart(int days) {
        int safeDays = Math.max(1, Math.min(31, days));
        LocalDate today = LocalDate.now(ZONE);
        LocalDate fromDate = today.minusDays(safeDays - 1L);
        Instant from = fromDate.atStartOfDay(ZONE).toInstant();
        Instant to = today.plusDays(1).atStartOfDay(ZONE).toInstant();

        Map<LocalDate, InvoiceRepository.DailyRevenueRow> byDay = invoiceRepository
                .sumRevenueByDay(from, to, InvoiceStatus.COMPLETED.name())
                .stream()
                .collect(Collectors.toMap(InvoiceRepository.DailyRevenueRow::getDay, r -> r, (a, b) -> a));

        List<RevenueChartResponse.DailyPointResponse> points = new ArrayList<>(safeDays);
        for (int i = 0; i < safeDays; i++) {
            LocalDate date = fromDate.plusDays(i);
            InvoiceRepository.DailyRevenueRow row = byDay.get(date);
            BigDecimal revenue = row == null ? BigDecimal.ZERO : orZero(row.getRevenue());
            BigDecimal cogs = row == null ? BigDecimal.ZERO : orZero(row.getCogs());
            long orderCount = row == null || row.getOrderCount() == null ? 0 : row.getOrderCount();
            points.add(new RevenueChartResponse.DailyPointResponse(date, revenue, revenue.subtract(cogs), orderCount));
        }

        return new RevenueChartResponse(safeDays, points);
    }

    // Chi phí nhân sự: tổng lương thực nhận của tháng đã chốt lương,
    // chưa chốt thì tạm tính bằng tổng lương cơ bản (ngoại lệ 2.1: luôn có số để hiển thị).
    // Dashboard ưu tiên số chốt; fallback tự hết hiệu lực khi tháng có bảng lương APPROVED/PAID.
    @Cacheable(cacheNames = "dashboard", key = "'staff:' + #month", sync = true)
    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public StaffCostResponse getStaffCost(YearMonth month) {
        long payrolled = payrollRepository.countPayrolled(month.toString(), FINAL_PAYROLL);
        if (payrolled > 0) {
            BigDecimal total = orZero(payrollRepository.sumNetSalary(month.toString(), FINAL_PAYROLL));
            return new StaffCostResponse(month, payrolled, total, false);
        }
        LocalDate firstDay = month.atDay(1);
        LocalDate lastDay = month.atEndOfMonth();
        BigDecimal total = estimateMonthlyBaseSalary(firstDay, lastDay);
        long count = employeeRepository.countActive(firstDay, lastDay);
        return new StaffCostResponse(month, count, total, true);
    }

    // Tháng chưa chốt lương thì tạm tính bằng lương cơ bản, nhưng tính đúng tới
    // từng ngày đi làm: ai vào giữa tháng hay nghỉ giữa tháng chỉ tính phần ngày
    // còn làm, không cộng cả tháng.
    BigDecimal estimateMonthlyBaseSalary(LocalDate firstDay, LocalDate lastDay) {
        int daysInMonth = firstDay.lengthOfMonth();
        BigDecimal total = BigDecimal.ZERO;
        List<EmployeeRepository.ActiveSalaryRow> rows = employeeRepository.findActiveSalaries(firstDay, lastDay);
        if (rows == null) {
            return total;
        }
        for (EmployeeRepository.ActiveSalaryRow row : rows) {
            if (row.getBaseSalary() == null) {
                continue;
            }
            LocalDate start = row.getStartDate() == null || row.getStartDate().isBefore(firstDay)
                    ? firstDay
                    : row.getStartDate();
            LocalDate end = row.getEndDate() == null || row.getEndDate().isAfter(lastDay)
                    ? lastDay
                    : row.getEndDate();
            long days = ChronoUnit.DAYS.between(start, end) + 1;
            if (days > 0) {
                total = total.add(row.getBaseSalary().multiply(BigDecimal.valueOf(days))
                        .divide(BigDecimal.valueOf(daysInMonth), 2, RoundingMode.HALF_UP));
            }
        }
        return total;
    }

    // Quy đổi chi phí nhân sự cho cả kỳ. Từ khi UC19 có bảng lương theo tháng,
    // cộng từng tháng giao với kỳ: tháng đã chốt lấy net_salary, tháng chưa chốt
    // tạm tính theo lương cơ bản. Tháng đầu/cuối kỳ chỉ tính phần ngày giao nhau.
    BigDecimal staffCostForPeriod(LocalDate fromDate, LocalDate today) {
        BigDecimal total = BigDecimal.ZERO;
        YearMonth endMonth = YearMonth.from(today);
        for (YearMonth month = YearMonth.from(fromDate); !month.isAfter(endMonth); month = month.plusMonths(1)) {
            LocalDate monthFirst = month.atDay(1);
            LocalDate monthLast = month.atEndOfMonth();
            LocalDate overlapStart = fromDate.isAfter(monthFirst) ? fromDate : monthFirst;
            LocalDate overlapEnd = today.isBefore(monthLast) ? today : monthLast;
            if (overlapStart.isAfter(overlapEnd)) {
                continue;
            }

            long payrolled = payrollRepository.countPayrolled(month.toString(), FINAL_PAYROLL);
            BigDecimal monthlyTotal = payrolled > 0
                    ? orZero(payrollRepository.sumNetSalary(month.toString(), FINAL_PAYROLL))
                    : estimateMonthlyBaseSalary(monthFirst, monthLast);
            if (monthlyTotal.signum() == 0) {
                continue;
            }

            long overlapDays = ChronoUnit.DAYS.between(overlapStart, overlapEnd) + 1;
            if (overlapDays >= month.lengthOfMonth()) {
                total = total.add(monthlyTotal);
            } else {
                total = total.add(monthlyTotal.multiply(BigDecimal.valueOf(overlapDays))
                        .divide(BigDecimal.valueOf(month.lengthOfMonth()), 2, RoundingMode.HALF_UP));
            }
        }
        return total;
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
