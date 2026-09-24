package com.smallbizmanager.backend.service;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.DisabledException;
import org.springframework.security.authentication.LockedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import com.smallbizmanager.backend.config.JwtConfig;
import com.smallbizmanager.backend.dto.request.ChangePasswordRequest;
import com.smallbizmanager.backend.dto.request.LoginRequest;
import com.smallbizmanager.backend.dto.request.RefreshRequest;
import com.smallbizmanager.backend.dto.response.LoginResponse;
import com.smallbizmanager.backend.dto.response.RefreshResponse;
import com.smallbizmanager.backend.entity.User;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.security.CustomUserDetailsService;
import com.smallbizmanager.backend.util.JwtUtil;

import io.jsonwebtoken.Claims;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class AuthService {

    UserRepository userRepository;
    AuthenticationManager authenticationManager;
    CustomUserDetailsService userDetailsService;
    JwtService jwtService;
    JwtConfig jwtConfig;
    JwtUtil jwtUtil;
    PasswordEncoder passwordEncoder;

    public LoginResponse login(LoginRequest request) {
        try {
            authenticationManager.authenticate(
                    new UsernamePasswordAuthenticationToken(request.username(), request.password()));
        } catch (LockedException ex) {
            throw new AppException("ACCOUNT_LOCKED", "Tài khoản đã bị khóa", HttpStatus.FORBIDDEN);
        } catch (DisabledException ex) {
            throw new AppException("ACCOUNT_DISABLED", "Tài khoản đã bị vô hiệu hóa", HttpStatus.FORBIDDEN);
        } catch (BadCredentialsException ex) {
            throw new AppException("INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng", HttpStatus.UNAUTHORIZED);
        } catch (AuthenticationException ex) {
            log.warn("Đăng nhập thất bại cho username={}: {}", request.username(), ex.getMessage());
            throw new AppException("AUTHENTICATION_FAILED", "Xác thực thất bại", HttpStatus.UNAUTHORIZED);
        }

        User user = userRepository.findByUsername(request.username())
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));
        UserDetails userDetails = userDetailsService.loadUserByUsername(request.username());
        List<String> roles = userRepository.findRoleCodesByUsername(request.username());

        String accessToken = jwtService.generateAccessToken(userDetails);
        String refreshToken = jwtService.generateRefreshToken(userDetails);

        jwtUtil.storeRefreshToken(
            user.getUsername(),
            jwtService.extractClaim(refreshToken, Claims::getId),
            jwtConfig.getRefreshTokenExpirationMs()
        );

        return new LoginResponse(
                accessToken,
                refreshToken,
                "Bearer",
                jwtConfig.getAccessTokenExpirationMs(),
                user.getId(),
                user.getUsername(),
                user.getFullName(),
                user.getPhone(),
                user.getEmail(),
                roles);
    }

    public void logout(String accessToken, String refreshToken) {
        jwtUtil.blacklistAccessToken(accessToken);
        jwtUtil.revokeRefreshToken(refreshToken);
    }


    public RefreshResponse refresh(RefreshRequest request){
        String refreshToken = request.refreshToken();

        if (!jwtService.isTokenValid(refreshToken) || !jwtService.isRefreshToken(refreshToken)) {
            throw new AppException("TOKEN_UNAUTHORIZED", "Token không hợp lệ", HttpStatus.UNAUTHORIZED);
        }

        String username = jwtService.extractUsername(refreshToken);
        String refreshJti = jwtService.extractClaim(refreshToken, Claims::getId);
        if (!jwtUtil.consumeRefreshToken(username, refreshJti)) {
            throw new AppException("TOKEN_UNAUTHORIZED", "Token không hợp lệ", HttpStatus.UNAUTHORIZED);
        }

        UserDetails userDetails;
        try {
            userDetails = userDetailsService.loadUserByUsername(username);
        } catch (LockedException ex) {
            throw new AppException("ACCOUNT_LOCKED", "Tài khoản đã bị khóa", HttpStatus.FORBIDDEN);
        } catch (DisabledException ex) {
            throw new AppException("ACCOUNT_DISABLED", "Tài khoản đã bị vô hiệu hóa", HttpStatus.FORBIDDEN);
        }

        String newAccessToken = jwtService.generateAccessToken(userDetails);
        String newRefreshToken = jwtService.generateRefreshToken(userDetails);

        jwtUtil.storeRefreshToken(
            username,
            jwtService.extractClaim(newRefreshToken, Claims::getId),
            jwtConfig.getRefreshTokenExpirationMs()
        );

        return new RefreshResponse(newAccessToken, newRefreshToken);
    }

    public void changePassword(String accessToken, Long userId, ChangePasswordRequest request){
        if (!request.newPassword().equals(request.confirmPassword())) {
            throw new AppException("PASSWORD_NOT_MATCH", "Mật khẩu xác nhận không khớp", HttpStatus.BAD_REQUEST);
        }

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new AppException("USER_NOT_FOUND", "Không tìm thấy tài khoản", HttpStatus.NOT_FOUND));

        if (!passwordEncoder.matches(request.oldPassword(), user.getPassword())) {
            throw new AppException("INVALID_OLD_PASSWORD", "Mật khẩu hiện tại không đúng", HttpStatus.UNAUTHORIZED);
        }
        if (passwordEncoder.matches(request.newPassword(), user.getPassword())) {
            throw new AppException("PASSWORD_CONFLICT", "Mật khẩu mới phải khác mật khẩu hiện tại", HttpStatus.CONFLICT);
        }

        user.setPassword(passwordEncoder.encode(request.newPassword()));
        userRepository.save(user);

        jwtUtil.blacklistAccessToken(accessToken);

        jwtUtil.deleteAllRefreshTokens(user.getUsername());
    }

}
