package com.smallbizmanager.backend.dto;

import java.math.BigDecimal;

import com.smallbizmanager.backend.entity.ProductVariant;

public record InvoiceItemCalc(
    ProductVariant variant,
        BigDecimal quantity,
        BigDecimal unitPrice,
        BigDecimal discountRate,
        BigDecimal discountAmount,
        Long taxCategoryId,
        BigDecimal taxRate,
        BigDecimal lineSubtotal,
        BigDecimal lineDiscount,
        BigDecimal lineTax,
        BigDecimal lineTotal
) {

}
