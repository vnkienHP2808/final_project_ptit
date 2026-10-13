package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

public record LinkUserRequest(
    @NotEmpty(message = "Cần ít nhất 1 vai trò")
    List<@NotBlank(message = "Mã vai trò không được để trống") String> roleCodes
) {
}
