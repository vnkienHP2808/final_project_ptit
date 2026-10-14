package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentMethod;

public record OpeningPaymentResponse(
    Long paymentId,
    String paymentCode,
    BigDecimal amount,
    PaymentMethod paymentMethod,
    LocalDate paymentDate,
    BigDecimal remainingOpeningBalance,
    BigDecimal orderDebt,
    BigDecimal totalDebt
) {

}
