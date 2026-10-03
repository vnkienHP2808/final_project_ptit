package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;

public record PurchaseOrderSummaryResponse(
    Long id,
    String code,
    LocalDate date,
    PurchaseOrderStatus status,
    BigDecimal subtotal,
    BigDecimal taxAmount,
    BigDecimal totalAmount,
    BigDecimal paidAmount,
    PaymentStatus paymentStatus
) {

}
