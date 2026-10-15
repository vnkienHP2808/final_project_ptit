package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

// Kết quả tính trợ cấp thôi việc (Đ46: 1/2 tháng × năm) / mất việc
// (Đ47: 1 tháng × năm, tối thiểu 2 tháng) trên thời gian chưa tham gia BHTN
public record TerminationBenefitResponse(
    Long employeeId,
    String employeeCode,
    String fullName,
    long tenureMonths,
    long contributedMonths,
    // Số tháng đã hưởng trợ cấp các lần trước (tự trừ khi tính)
    long previouslyPaidMonths,
    long eligibleMonths,
    double eligibleYears,
    BigDecimal avgWage,
    BigDecimal severanceAmount,
    BigDecimal jobLossAmount,
    BigDecimal payableAmount,
    String appliedRule,
    String note
) {
}
