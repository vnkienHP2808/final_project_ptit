package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record ProductSumary(
    Long productId,
    String name,
    String description,
    String unit,
    String categoryName,
    String taxName,
    BigDecimal taxRate,
    Long totalVariant,
    BigDecimal totalQuantity,
    String imageUrl
) {

}
