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
}