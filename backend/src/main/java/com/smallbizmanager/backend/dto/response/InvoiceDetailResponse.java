package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;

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
    String status,
    LocalDateTime createdAt,
    String createdByName,

    Long originalInvoiceId,
    String originalInvoiceCode,
    String returnReason,

    // điểm tích lũy hóa đơn này mang lại cho khách (0: khách lẻ, chưa hoàn tất, trả hàng)
    int earnedPoints,
    List<InvoiceItemDetailResponse> items,
    List<StockWarningResponse> stockWarnings
) {
    public record InvoiceItemDetailResponse(
        Long id,
        Long originalInvoiceItemId,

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
}