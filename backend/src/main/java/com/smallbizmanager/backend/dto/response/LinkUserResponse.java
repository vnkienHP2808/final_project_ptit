package com.smallbizmanager.backend.dto.response;

// Kết quả liên kết tài khoản: reused = true khi dùng lại tài khoản cũ đã bị gỡ liên kết
public record LinkUserResponse(
    String username,
    boolean reused
) {
}
