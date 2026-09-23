package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record LoginResponse(
        String accessToken,
        String refreshToken,
        String tokenType,
        long expiresIn,
        Long userId,
        String username,
        String fullName,
        String phone, 
        String email,
        List<String> roles) {
}
