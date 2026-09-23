package com.smallbizmanager.backend.service;

import java.time.Duration;
import java.util.Date;
import java.util.List;
import java.util.Objects;

import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;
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
    StringRedisTemplate stringRedisTemplate;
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

        stringRedisTemplate.opsForValue().set(
            refreshKey(user.getUsername(), jwtService.extractClaim(refreshToken, Claims::getId)),
            "1",
            Duration.ofMillis(jwtConfig.getRefreshTokenExpirationMs())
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

    // redis lưu refresh: refresh:{username}:{jti} = 1
    public void logout(String accessToken, String refreshToken) {
        revokeAccessToken(accessToken);
        revokeRefreshToken(refreshToken);
    }

    // redis lưu: blacklist:{jtiAccessToken} = 1
    private void revokeAccessToken(String accessToken) {
        try {
            if (accessToken == null || accessToken.isBlank()) {
                return;
            }
            String jti = jwtService.extractClaim(accessToken, Claims::getId);
            Date expiration = jwtService.extractClaim(accessToken, Claims::getExpiration);
            long ttl = expiration.getTime() - System.currentTimeMillis();
            if (ttl > 0) {
                stringRedisTemplate.opsForValue().set(
                    "blacklist:" + jti,
                    "1",
                    Duration.ofMillis(ttl)
                );
            }
        } catch (Exception ex) {
            log.debug("Bỏ qua access token khi logout: {}", ex.getMessage());
        }
    }

    private String refreshKey(String username, String jti) {
        return "refresh:" + username + ":" + jti;
    }

    private void revokeRefreshToken(String refreshToken) {
        try {
            if (refreshToken == null || refreshToken.isBlank()) {
                return;
            }
            String username = jwtService.extractUsername(refreshToken);
            String jti = jwtService.extractClaim(refreshToken, Claims::getId);
            stringRedisTemplate.delete(refreshKey(username, jti));

        } catch (Exception ex) {
            log.debug("Bỏ qua refresh token khi logout: {}", ex.getMessage());
        }
    }

    private void deleteAllRefreshTokens(String username) {
        try {
            ScanOptions options = ScanOptions.scanOptions()
                    .match("refresh:" + username + ":*")
                    .count(100)
                    .build();
            try (Cursor<String> cursor = stringRedisTemplate.scan(options)) {
                while (cursor.hasNext()) {
                    stringRedisTemplate.delete(cursor.next());
                }
            }
        } catch (Exception ex) {
            log.warn("Không xóa được refresh token của {}: {}", username, ex.getMessage());
        }
    }


    public RefreshResponse refresh(RefreshRequest request){
        String refreshToken = request.refreshToken();

        if (!jwtService.isTokenValid(refreshToken) || !jwtService.isRefreshToken(refreshToken)) {
            throw new AppException("TOKEN_UNAUTHORIZED", "Token không hợp lệ", HttpStatus.UNAUTHORIZED);
        }

        String username = jwtService.extractUsername(refreshToken);
        String refreshJti = jwtService.extractClaim(refreshToken, Claims::getId);
        String stored = stringRedisTemplate.opsForValue().getAndDelete(refreshKey(username, refreshJti));
        if (!Objects.equals("1", stored)) {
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

        stringRedisTemplate.opsForValue().set(
            refreshKey(username, jwtService.extractClaim(newRefreshToken, Claims::getId)),
            "1",
            Duration.ofMillis(jwtConfig.getRefreshTokenExpirationMs())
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

        revokeAccessToken(accessToken);

        deleteAllRefreshTokens(user.getUsername());
    }

}
