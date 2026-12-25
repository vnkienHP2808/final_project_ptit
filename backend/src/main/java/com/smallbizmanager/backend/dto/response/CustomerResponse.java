package com.smallbizmanager.backend.dto.response;

import com.smallbizmanager.backend.enums.CustomerGroup;

public record CustomerResponse(
    Long id,
    String code,
    String name,
    String phone,
    String email,
    String address,
    CustomerGroup customerGroup,
    Long customerGroupPolicyId,
    Integer point,
    String note

) {

}
