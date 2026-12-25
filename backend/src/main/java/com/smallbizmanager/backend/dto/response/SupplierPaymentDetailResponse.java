package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.SupplierPaymentKind;

public record SupplierPaymentDetailResponse(
    Long id,
    String code,
    Long supplierId,
    String supplierCode,
    String supplierName,
    BigDecimal amount,
    PaymentMethod paymentMethod,
    LocalDate paymentDate,
    SupplierPaymentKind kind,
    String note,
    String createdBy,
    Instant createdAt,
    List<AllocationDetail> allocations
) {
    public record AllocationDetail(
        Long purchaseOrderId,
        String purchaseOrderCode,
        LocalDate purchaseOrderDate,
        BigDecimal purchaseOrderTotalAmount,
        BigDecimal amount
    ) {}
}