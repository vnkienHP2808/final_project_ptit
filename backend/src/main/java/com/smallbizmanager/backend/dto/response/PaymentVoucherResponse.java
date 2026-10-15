package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentMethod;

public record PaymentVoucherResponse(
    Long id,
    String period,
    BigDecimal amount,
    PaymentMethod method,
    LocalDate paidDate,
    String note
) {
}
