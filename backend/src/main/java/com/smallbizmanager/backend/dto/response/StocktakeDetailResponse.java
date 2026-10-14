package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.util.List;

public record StocktakeDetailResponse(
    StocktakeResponse stocktakeResponse,
    List<StocktakeItemResponse> items
) {
    public record  StocktakeItemResponse(
        Long id,
        String variantName,
        BigDecimal systemQuantity,
        BigDecimal actualQuantity,
        BigDecimal difference
    ) {
    }
}
