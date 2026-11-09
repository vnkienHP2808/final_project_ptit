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
        // Giảm trừ gia cảnh đang áp dụng khi tính dòng lương này (0 với hợp đồng thử việc).
        BigDecimal selfDeduction,
        BigDecimal dependentDeduction,
        int dependentsCount,
        boolean probation,
        BigDecimal taxableIncome,
        BigDecimal pitAmount,
        BigDecimal otherDeduction,
        BigDecimal netSalary,
        PayrollStatus status) {
}
