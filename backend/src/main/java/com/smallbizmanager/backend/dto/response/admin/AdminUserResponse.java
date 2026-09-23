package com.smallbizmanager.backend.dto.response.admin;

import java.time.Instant;
import java.util.List;

import com.smallbizmanager.backend.enums.UserStatus;

public record AdminUserResponse(
    Long id,
    String fullName,
    String username,
    String email,
    String phone,
    UserStatus status,
    List<String> roles,
    Instant createdAt
) {

}
