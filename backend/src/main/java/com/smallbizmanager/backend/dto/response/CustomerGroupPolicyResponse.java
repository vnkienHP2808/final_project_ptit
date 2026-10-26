package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.CustomerGroup;

public record CustomerGroupPolicyResponse(
    Long id,
    CustomerGroup customerGroup,
    BigDecimal defaultDiscountRate,
    BigDecimal maxDiscountRate
) {
}
