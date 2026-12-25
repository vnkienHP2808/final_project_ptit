package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.temporal.ChronoUnit;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.StaffCostResponse;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Chi phí nhân sự cho dashboard. Các method không có @Transactional chạy trong transaction
// REPEATABLE_READ của DashboardService (người gọi); chỉ getStaffCost tự mở transaction vì được gọi trực tiếp.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class DashboardStaffCostService {

    static final List<PayrollStatus> FINAL_PAYROLL = List.of(PayrollStatus.APPROVED, PayrollStatus.PAID);

    EmployeeRepository employeeRepository;
    PayrollRepository payrollRepository;

    // Chi phí nhân sự: tổng lương thực nhận của tháng đã chốt lương
    // chưa chốt thì tạm tính bằng tổng lương cơ bản
    // Dashboard ưu tiên số chốt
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

    public Map<YearMonth, BigDecimal> monthlyTotals(LocalDate from, LocalDate to) {
        Map<YearMonth, BigDecimal> totals = new LinkedHashMap<>();
        YearMonth endMonth = YearMonth.from(to);
        for (YearMonth month = YearMonth.from(from); !month.isAfter(endMonth); month = month.plusMonths(1)) {
            totals.put(month, monthlyStaffTotal(month));
        }
        return totals;
    }

    public BigDecimal costForPeriod(LocalDate from, LocalDate to) {
        return costForPeriod(from, to, monthlyTotals(from, to));
    }

    // Quy đổi chi phí nhân sự cho cả kỳ. Từ khi UC19 có bảng lương theo tháng,
    // cộng từng tháng giao với kỳ: tháng đã chốt lấy net_salary, tháng chưa chốt
    // tạm tính theo lương cơ bản. Tháng đầu/cuối kỳ chỉ tính phần ngày giao nhau.
    public BigDecimal costForPeriod(LocalDate from, LocalDate to, Map<YearMonth, BigDecimal> monthlyTotals) {
        BigDecimal total = BigDecimal.ZERO;
        YearMonth endMonth = YearMonth.from(to);
        for (YearMonth month = YearMonth.from(from); !month.isAfter(endMonth); month = month.plusMonths(1)) {
            LocalDate monthFirst = month.atDay(1);
            LocalDate monthLast = month.atEndOfMonth();
            LocalDate overlapStart = from.isAfter(monthFirst) ? from : monthFirst;
            LocalDate overlapEnd = to.isBefore(monthLast) ? to : monthLast;
            if (overlapStart.isAfter(overlapEnd)) {
                continue;
            }

            BigDecimal monthlyTotal = monthlyTotals.getOrDefault(month, BigDecimal.ZERO);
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

    public Map<LocalDate, BigDecimal> dailyCost(LocalDate from, LocalDate to, Map<YearMonth, BigDecimal> monthlyTotals) {
        Map<LocalDate, BigDecimal> result = new HashMap<>();
        YearMonth endMonth = YearMonth.from(to);
        for (YearMonth month = YearMonth.from(from); !month.isAfter(endMonth); month = month.plusMonths(1)) {
            BigDecimal perDay = monthlyTotals.getOrDefault(month, BigDecimal.ZERO)
                    .divide(BigDecimal.valueOf(month.lengthOfMonth()), 8, RoundingMode.HALF_UP);
            LocalDate start = from.isAfter(month.atDay(1)) ? from : month.atDay(1);
            LocalDate end = to.isBefore(month.atEndOfMonth()) ? to : month.atEndOfMonth();
            for (LocalDate date = start; !date.isAfter(end); date = date.plusDays(1)) {
                result.put(date, perDay);
            }
        }
        return result;
    }

    // chi phí nhân sự của một tháng: lấy số đã chốt lương, chưa chốt thì tạm tính theo lương cơ bản
    private BigDecimal monthlyStaffTotal(YearMonth month) {
        long payrolled = payrollRepository.countPayrolled(month.toString(), FINAL_PAYROLL);
        return payrolled > 0
                ? orZero(payrollRepository.sumNetSalary(month.toString(), FINAL_PAYROLL))
                : estimateMonthlyBaseSalary(month.atDay(1), month.atEndOfMonth());
    }

    // Tháng chưa chốt lương thì tạm tính bằng lương cơ bản, nhưng tính đúng tới từng ngày làm
    private BigDecimal estimateMonthlyBaseSalary(LocalDate firstDay, LocalDate lastDay) {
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

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}