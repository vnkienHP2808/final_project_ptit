package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.CustomerGroup;

public record CustomerPosResponse(
    Long id,
    String code,
    String name,
    String phone,
    CustomerGroup customerGroup,
    Integer point,
    BigDecimal defaultDiscountAmount,
    BigDecimal maxDiscountRate
) {

}
