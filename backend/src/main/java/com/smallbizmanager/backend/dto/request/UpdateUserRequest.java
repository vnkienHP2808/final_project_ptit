package com.smallbizmanager.backend.dto.request;

import java.util.List;

import jakarta.validation.constraints.Pattern;

public record UpdateUserRequest(
    String fullname,

    @Pattern(
        regexp = "^0\\d{9}$",
        message = "Số điện thoại phải bắt đầu bằng 0 và có đúng 10 chữ số"
    )
    String phone,

    List<String> roles,

    // Liên kết tài khoản với hồ sơ nhân viên (optional)
    Long employeeId,

    // Chỉ gỡ liên kết khi được yêu cầu rõ ràng; null employeeId vẫn giữ nguyên như trước.
    Boolean unlinkEmployee
) {
    public UpdateUserRequest(String fullname, String phone, List<String> roles, Long employeeId) {
        this(fullname, phone, roles, employeeId, false);
    }
}
