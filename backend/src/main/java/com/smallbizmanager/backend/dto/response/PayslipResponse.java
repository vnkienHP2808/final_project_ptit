package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.PayrollStatus;

// Phiếu lương 1 nhân viên 1 kỳ: các khoản + kỳ hạn trả + lãi chậm trả
public record PayslipResponse(
    Long payrollId,
    String employeeCode,
    String fullName,
    String period,
    BigDecimal baseSalary,
    BigDecimal mainSalary,
    BigDecimal otAmount,
    BigDecimal holidayAmount,
    BigDecimal weekendAmount,
    BigDecimal nightAmount,
    BigDecimal stoppageAmount,
    BigDecimal bonusAmount,
    BigDecimal kpiAmount,
    BigDecimal customAmount,
    BigDecimal advanceAmount,
    BigDecimal allowance,
    BigDecimal grossIncome,
    BigDecimal insuranceDeduction,
    BigDecimal pitAmount,
    BigDecimal netSalary,
    PayrollStatus status,
    LocalDate paymentDueDate,
    long lateDays,
    BigDecimal lateInterest,
    List<String> warnings
) {
}
