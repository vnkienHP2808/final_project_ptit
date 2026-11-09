package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record VariantPosResponse(
    Long id,
    String sku,
    String barcode,
    String variantName,
    BigDecimal salePrice,
    String unit,
    BigDecimal maxDiscountRate,
    BigDecimal taxRate,
    BigDecimal instock
) {

}
