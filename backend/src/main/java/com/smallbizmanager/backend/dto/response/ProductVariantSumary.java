package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.Map;

public record ProductVariantSumary(
    Long productVariantId,
    String sku,
    String barcode,
    String variantName,
    String unit,
    Map<String, Object> attributes,
    BigDecimal costPrice,
    BigDecimal salePrice,
    BigDecimal minimumStock,
    BigDecimal stockQuantity
) {

}
