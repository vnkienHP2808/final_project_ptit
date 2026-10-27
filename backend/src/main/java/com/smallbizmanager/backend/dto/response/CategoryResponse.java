package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.Instant;

public record CategoryResponse(
    Long id,
    String name,
    BigDecimal maxDiscountRate,
    Long productCount,
    Instant createdAt,
    Instant updatedAt
) {

    public CategoryResponse(Long id, String name, BigDecimal maxDiscountRate) {
        this(id, name, maxDiscountRate, 0L, null, null);
    }
}