package com.smallbizmanager.backend.dto;

import java.math.BigDecimal;

public record CartLine(
    Long variantId,
    BigDecimal quantity,
    BigDecimal discountRate) 
{
}
