package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

public record LinkUserRequest(
    @NotNull(message = "Vai trò không được để trống")
    @NotEmpty(message = "Cần ít nhất 1 vai trò")
    List<String> roleCodes
) {
}
