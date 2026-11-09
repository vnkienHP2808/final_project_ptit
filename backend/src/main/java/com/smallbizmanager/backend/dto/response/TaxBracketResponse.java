package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

public record TaxBracketResponse(
        Long id,
        Integer bracketOrder,
        BigDecimal lowerBound,
        BigDecimal upperBound,
        BigDecimal rate
) {
}
