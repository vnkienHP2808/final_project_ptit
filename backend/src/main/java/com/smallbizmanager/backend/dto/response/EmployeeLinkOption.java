package com.smallbizmanager.backend.dto.response;

// Lựa chọn hồ sơ nhân viên để liên kết với tài khoản ở màn hình quản trị.
public record EmployeeLinkOption(
    Long id,
    String code,
    String fullName,
    String email,
    Long userId
) {
}
