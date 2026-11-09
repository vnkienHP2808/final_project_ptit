package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record StockWarningResponse(
    Long variantId,
    String sku,
    String variantName,
    BigDecimal availableStock
) {}