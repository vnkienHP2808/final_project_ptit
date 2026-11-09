package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

import com.smallbizmanager.backend.enums.PurchaseOrderStatus;

public record PurchaseOrderDetailResponse(
    Long id,
    String code,
    String supplierName,
    String warehouseName,
    String supplierInvoiceNo,
    LocalDate date,
    LocalDate dueDate,
    PurchaseOrderStatus status,
    BigDecimal subtotal,
    BigDecimal taxAmount,
    BigDecimal totalAmount,
    String note,
    List<PurchaseOrderItemResponse> items
) {
    public record PurchaseOrderItemResponse(
        Long variantId,
        String sku,
        BigDecimal quantity,
        String unit,
        BigDecimal unitCost,
        BigDecimal taxRate,
        BigDecimal taxAmount,
        BigDecimal lineTotal,
        String productName,
        String variantName
    ) {}
}
