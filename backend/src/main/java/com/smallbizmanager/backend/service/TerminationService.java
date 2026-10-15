package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.TerminationBenefitRequest;
import com.smallbizmanager.backend.dto.response.TerminationBenefitResponse;
import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.TerminationReason;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BhtnHistoryRepository;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;
import com.smallbizmanager.backend.repository.SeverancePaymentRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Trợ cấp thôi việc (Đ46) / mất việc (Đ47 BLLĐ) tính trên thời gian làm việc
// chưa tham gia BHTN: tháng trong hệ thống tra từ bảng lương (bhtn_amount > 0),
// tháng trước hệ thống tra từ lịch sử đóng do HR nhập (Đ8 NĐ 145/2020).
// Thiếu lịch sử thì tháng đó tạm tính đủ điều kiện, HR đối chiếu khi chi.
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class TerminationService {

    EmployeeRepository employeeRepository;
    PayrollRepository payrollRepository;
    BhtnHistoryRepository bhtnHistoryRepository;
    SeverancePaymentRepository severancePaymentRepository;

    @Transactional(readOnly = true)
    public TerminationBenefitResponse calculate(TerminationBenefitRequest request) {
        Employee employee = employeeRepository.findById(request.employeeId())
                .filter(e -> !Boolean.TRUE.equals(e.getIsDeleted()))
                .orElseThrow(() -> new AppException("EMPLOYEE_NOT_FOUND",
                        "Nhân viên không tồn tại", HttpStatus.NOT_FOUND));
        if (employee.getStartDate() == null || request.endDate().isBefore(employee.getStartDate())) {
            throw new AppException("INVALID_TERMINATION_DATES",
                    "Ngày chấm dứt phải sau hoặc bằng ngày vào làm", HttpStatus.BAD_REQUEST);
        }
        long tenureMonths = ChronoUnit.MONTHS.between(
                employee.getStartDate().withDayOfMonth(1),
                request.endDate().withDayOfMonth(1)) + 1;

        // Tháng đã đóng BHTN: từ bảng lương trong hệ thống + lịch sử ngoài hệ thống
        java.util.Set<String> contributed = new java.util.HashSet<>(
                payrollRepository.findBhtnContributedPeriods(employee.getId()));
        bhtnHistoryRepository.findByEmployeeIdOrderByPeriodAsc(employee.getId()).stream()
                .filter(h -> h.getAmount() != null && h.getAmount().signum() > 0)
                .map(h -> h.getPeriod())
                .forEach(contributed::add);
        long eligibleMonths = 0;
        java.time.YearMonth cursor = java.time.YearMonth.from(employee.getStartDate());
        java.time.YearMonth end = java.time.YearMonth.from(request.endDate());
        while (!cursor.isAfter(end)) {
            if (!contributed.contains(cursor.toString())) {
                eligibleMonths++;
            }
            cursor = cursor.plusMonths(1);
        }
        double eligibleYears = roundHalfYear(eligibleMonths);

        BigDecimal avgWage = averageWage(employee);
        BigDecimal severance = vnd(avgWage.multiply(BigDecimal.valueOf(0.5 * eligibleYears)));

        BigDecimal jobLoss = BigDecimal.ZERO;
        String appliedRule = "Đ46 — trợ cấp thôi việc: 1/2 tháng lương × số năm";
        boolean restructure = request.reason() == TerminationReason.RESTRUCTURE
                || request.reason() == TerminationReason.MERGER;
        if (restructure) {
            if (tenureMonths < 12) {
                throw new AppException("JOB_LOSS_NOT_ELIGIBLE",
                        "Trợ cấp mất việc yêu cầu làm việc từ đủ 12 tháng trở lên",
                        HttpStatus.BAD_REQUEST);
            }
            // Đ47: mỗi năm 1 tháng lương, ít nhất 2 tháng
            BigDecimal months = BigDecimal.valueOf(Math.max(2.0, eligibleYears));
            jobLoss = vnd(avgWage.multiply(months));
            appliedRule = "Đ47 — trợ cấp mất việc: 1 tháng lương × số năm, tối thiểu 2 tháng";
        }
        BigDecimal payable = restructure ? jobLoss : severance;
        long contributedMonths = tenureMonths - eligibleMonths;
        // Trừ thời gian đã hưởng trợ cấp các lần trước (sổ chi của nhân viên)
        long previouslyCovered = severancePaymentRepository.sumCoveredMonths(employee.getId());
        long netEligibleMonths = Math.max(0, eligibleMonths - previouslyCovered);
        double netEligibleYears = roundHalfYear(netEligibleMonths);
        BigDecimal netSeverance = vnd(avgWage.multiply(BigDecimal.valueOf(0.5 * netEligibleYears)));
        BigDecimal netJobLoss = BigDecimal.ZERO;
        if (restructure) {
            BigDecimal months = BigDecimal.valueOf(Math.max(2.0, netEligibleYears));
            netJobLoss = netEligibleMonths == 0 ? BigDecimal.ZERO : vnd(avgWage.multiply(months));
        }
        BigDecimal netPayable = restructure ? netJobLoss : netSeverance;
        return new TerminationBenefitResponse(
                employee.getId(), employee.getCode(), employee.getFullName(),
                tenureMonths, contributedMonths, previouslyCovered,
                netEligibleMonths, netEligibleYears, vnd(avgWage),
                netSeverance, netJobLoss, netPayable, appliedRule,
                "Tháng đã đóng BHTN hưởng trợ cấp thất nghiệp thay vì trợ cấp này; "
                        + "tháng thiếu lịch sử tạm tính đủ điều kiện, HR đối chiếu khi chi; "
                        + "số năm lẻ ≤ 6 tháng tính 1/2 năm, trên 6 tháng tính 1 năm");
    }

    // Bình quân tiền lương 6 tháng liền kề trước khi chấm dứt (lấy base_salary
    // các kỳ đã tính, thiếu thì dùng lương cơ bản hiện tại)
    BigDecimal averageWage(Employee employee) {
        List<Payroll> rows = payrollRepository
                .findByEmployeeIdOrderByPeriodDesc(employee.getId());
        List<BigDecimal> last = rows.stream()
                .limit(6)
                .map(r -> r.getBaseSalary() == null ? BigDecimal.ZERO : r.getBaseSalary())
                .filter(v -> v.signum() > 0)
                .toList();
        if (last.isEmpty()) {
            return employee.getBaseSalary() == null ? BigDecimal.ZERO : employee.getBaseSalary();
        }
        BigDecimal sum = last.stream().reduce(BigDecimal.ZERO, BigDecimal::add);
        return sum.divide(BigDecimal.valueOf(last.size()), 10, RoundingMode.HALF_UP);
    }

    // Năm lẻ: ≤ 6 tháng tính 1/2 năm, trên 6 tháng tính 1 năm
    static double roundHalfYear(long months) {
        long years = months / 12;
        long odd = months % 12;
        if (odd == 0) {
            return years;
        }
        return years + (odd <= 6 ? 0.5 : 1.0);
    }

    BigDecimal vnd(BigDecimal value) {
        return (value == null ? BigDecimal.ZERO : value).setScale(0, RoundingMode.HALF_UP);
    }
}
