package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.Instant;

import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;

public record InvoiceSummaryResponse(
        Long id,
        String code,
        String customerName,
        String customerPhone,
        String warehouseName,
        InvoiceType type,
        PaymentMethod paymentMethod,
        BigDecimal subtotal,
        BigDecimal discountAmount,
        BigDecimal taxAmount,
        BigDecimal totalAmount,
        InvoiceStatus status,
        Instant createdAt,
        String createdByName
) {
}
