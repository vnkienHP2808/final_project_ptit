package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record UpdateUserRequest(
    @NotNull(message = "Id không được thiếu")
    Long id,

    String fullname,

    @Pattern(
        regexp = "^0\\d{9}$",
        message = "Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số"
    )
    String phone,

    List<String> roles
) {

}
