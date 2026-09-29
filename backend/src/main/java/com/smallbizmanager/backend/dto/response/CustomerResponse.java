package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;

import com.smallbizmanager.backend.enums.CustomerGroup;

public record CustomerResponse(
    Long id,
    String code,
    String name,
    String phone,
    String email,
    String address,
    CustomerGroup customerGroup,
    BigDecimal creditLimit,
    Integer point,
    BigDecimal debt

) {

}
