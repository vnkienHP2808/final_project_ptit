package com.smallbizmanager.backend.controller;


import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.ChangePasswordRequest;
import com.smallbizmanager.backend.dto.request.LoginRequest;
import com.smallbizmanager.backend.dto.request.LogoutRequest;
import com.smallbizmanager.backend.dto.request.RefreshRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.LoginResponse;
import com.smallbizmanager.backend.dto.response.RefreshResponse;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.AuthService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/auth")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class AuthController {

    AuthService authService;

    @PostMapping("/login")
    public ApiResponse<LoginResponse> login(@Valid @RequestBody LoginRequest request) {
        LoginResponse data = authService.login(request);
        return new ApiResponse<>(200, "Đăng nhập thành công", data);
    }

    @PostMapping("/logout")
    @PreAuthorize("isAuthenticated()")
    public ApiResponse<Void> logout(
            @RequestHeader(value = "Authorization", required = false) String authHeader,
            @Valid @RequestBody LogoutRequest request) {
        String accessToken = (authHeader != null && authHeader.startsWith("Bearer "))
                ? authHeader.substring(7)
                : null;
        authService.logout(accessToken, request.refreshToken());

        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Đăng xuất tài khoản thành công")
                        .build();
    }

    @PostMapping("/refresh")
    public ApiResponse<RefreshResponse> refresh(@Valid @RequestBody RefreshRequest request){

        RefreshResponse response = authService.refresh(request);

        return ApiResponse.<RefreshResponse>builder()
                        .code(200)
                        .message("Thành công")
                        .data(response)
                        .build();
    }

    @PostMapping("/change-password")
    @PreAuthorize("isAuthenticated()")
    public ApiResponse<Void> changePassword(
            @RequestHeader(value = "Authorization", required = false) String authHeader,
            @AuthenticationPrincipal CustomUserDetails me,
            @Valid @RequestBody ChangePasswordRequest request) {
        
        String accessToken = (authHeader != null && authHeader.startsWith("Bearer "))
                ? authHeader.substring(7)
                : null;
        authService.changePassword(accessToken, me.getUserId(), request);

        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Đổi mật khẩu thành công")
                        .build();
    }
}
