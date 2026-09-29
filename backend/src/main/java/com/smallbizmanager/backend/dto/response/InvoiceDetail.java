package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.PaymentStatus;

public record InvoiceDetail(
    Long customerId,
    String customerName,
    String phone,
    String email,

    // Công nợ hiện tại = SUM(total - paid) các hóa đơn chưa PAID
    BigDecimal debt,

    long totalElements,
    int totalPages,

    List<InvoiceSummary> invoices
) {
    public record InvoiceSummary(
        Long invoiceId,
        String code,
        Instant createdAt,
        InvoiceType type,
        PaymentMethod paymentMethod,
        BigDecimal subtotal,
        BigDecimal discountAmount,
        BigDecimal taxAmount,
        BigDecimal totalAmount,
        BigDecimal paidAmount,

        // còn lại = totalAmount - paidAmount
        BigDecimal remaining,

        PaymentStatus paymentStatus,
        InvoiceStatus status,
        Long itemCount
    ) {}
}
