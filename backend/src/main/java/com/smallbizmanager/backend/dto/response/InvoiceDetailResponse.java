package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.PaymentStatus;

public record InvoiceDetailResponse(
    Long id,
    String code,
    InvoiceType type,
    String customerName,
    String customerPhone,
    String warehouseName,
    BigDecimal subtotal,
    BigDecimal discountAmount,
    BigDecimal taxAmount,
    BigDecimal totalAmount,
    PaymentMethod paymentMethod,
    BigDecimal paidAmount,
    PaymentStatus paymentStatus,
    String status,
    LocalDateTime createdAt,
    String createdByName,
    List<InvoiceItemDetailResponse> items,
    List<StockWarningResponse> stockWarnings
) {
    public record InvoiceItemDetailResponse(
        Long variantId,
        String sku,
        String variantName,
        BigDecimal quantity,
        BigDecimal unitPrice,
        BigDecimal discountRate,
        BigDecimal discountAmount,
        BigDecimal taxRate,
        BigDecimal taxAmount,
        BigDecimal lineTotal
    ) {}

    public record StockWarningResponse(
        Long variantId,
        String sku,
        String variantName,
        BigDecimal requestedQuantity,
        BigDecimal availableStock
    ) {}
}