package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;

import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;

public record PurchaseOrderListResponse(
    Long id,
    String nameSupplier,
    String nameWarehouse,
    String code,
    String supplierInvoiceNo,
    LocalDate date,
    LocalDate dueDate,
    BigDecimal paidAmount,
    BigDecimal totalAmount,
    PaymentStatus paymentStatus,
    PurchaseOrderStatus status
) {

}
