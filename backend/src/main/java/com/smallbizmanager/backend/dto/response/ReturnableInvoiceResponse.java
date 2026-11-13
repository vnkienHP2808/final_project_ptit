package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

public record ReturnableInvoiceResponse(
    Long invoiceId,
    String code,
    Long customerId,
    String customerName,
    Long warehouseId,
    String warehouseName,
    List<ReturnableItem> items
) {
    public record ReturnableItem(
        Long invoiceItemId,
        Long variantId,
        String sku,
        String variantName,
        String unitName,            // products.unit, ví dụ "Chai", "Kg"
        BigDecimal unitPrice,
        BigDecimal discountRate,
        BigDecimal taxRate,
        BigDecimal soldQuantity,     // invoice_items.quantity của dòng gốc
        BigDecimal returnedQuantity, // tổng đã trả của dòng gốc
        BigDecimal returnableQuantity, // soldQuantity - returnedQuantity
        BigDecimal maxRefundAmount   // tiền tối đa có thể hoàn cho phần còn lại
    ) {}
}
