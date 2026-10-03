package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentMethod;

public record SupplierPaymentResponse(
    Long id,
    String code,
    BigDecimal amount,
    PaymentMethod paymentMethod,
    LocalDate paymentDate,
    String note
) {

}
