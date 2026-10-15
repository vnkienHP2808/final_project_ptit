package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

import com.smallbizmanager.backend.enums.PayrollStatus;

// 1 dòng trong bảng lương tháng: các khoản + cảnh báo riêng từng người (7.1/7.2/8.1)
public record PayrollRowResponse(
    Long payrollId,
    Long employeeId,
    String employeeCode,
    String fullName,
    String department,
    BigDecimal baseSalary,
    BigDecimal workDays,
    BigDecimal otHours,
    BigDecimal holidayDays,
    BigDecimal weekendDays,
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
    BigDecimal employerInsurance,
    BigDecimal taxableIncome,
    BigDecimal pitAmount,
    BigDecimal netSalary,
    PayrollStatus status,
    List<String> warnings
) {}
