package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.SeveranceType;

public record SeverancePaymentResponse(
    Long id,
    Long employeeId,
    String employeeCode,
    String fullName,
    SeveranceType benefitType,
    LocalDate paidDate,
    Integer coveredMonths,
    BigDecimal amount,
    String note
) {
}
