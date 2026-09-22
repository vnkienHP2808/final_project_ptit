package com.smallbizmanager.backend.dto.response;

public record RefreshResponse(
    String accessToken,
    String refreshToken
) {

}
