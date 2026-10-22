package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.PayrollStatus;

public record PayrollRowResponse(
        Long id,
        Long employeeId,
        String employeeCode,
        String fullName,
        BigDecimal baseSalary,
        int standardDays,
        BigDecimal workDays,
        BigDecimal attendanceSalary,
        // giờ làm thêm ban ngày và tiền làm thêm (miễn thuế TNCN — Đ.26 NĐ 253/2026)
        BigDecimal otHours,
        BigDecimal otAmount,
        BigDecimal allowance,
        BigDecimal bonus,
        BigDecimal totalIncome,
        BigDecimal insuranceBase,
        BigDecimal insuranceDeduction,
        BigDecimal taxableIncome,
        BigDecimal pitAmount,
        BigDecimal otherDeduction,
        BigDecimal netSalary,
        PayrollStatus status) {
}
