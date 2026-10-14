package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.PaymentMethod;

public record SupplierPaymentDetailResponse(
    Long id,
    String code,
    String supplierName,
    BigDecimal amount,
    PaymentMethod paymentMethod,
    LocalDate paymentDate,
    String note,
    List<AllocationDetail> allocations
) {
    public record AllocationDetail(
        Long purchaseOrderId,
        String purchaseOrderCode,
        BigDecimal amount
    ) {}
}
