package com.smallbizmanager.backend.service;

import java.time.Duration;
import java.util.Date;
import java.util.List;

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
            "refresh:" + user.getUsername(),
            jwtService.extractClaim(refreshToken, Claims::getId),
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

    // redis lưu refresh: refresh:username = jtiRefreshToken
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

    private void revokeRefreshToken(String refreshToken) {
        try {
            if (refreshToken == null || refreshToken.isBlank()) {
                return;
            }
            String username = jwtService.extractUsername(refreshToken);
            String jti = jwtService.extractClaim(refreshToken, Claims::getId);
            
            String key = "refresh:" + username;
            String storedJti = stringRedisTemplate.opsForValue().get(key);
            if (jti.equals(storedJti)) {
                stringRedisTemplate.delete(key);
            }

        } catch (Exception ex) {
            log.debug("Bỏ qua refresh token khi logout: {}", ex.getMessage());
        }
    }


    public RefreshResponse refresh(RefreshRequest request){
        String refreshToken = request.refreshToken();

        if (!jwtService.isTokenValid(refreshToken) || !jwtService.isRefreshToken(refreshToken)) {
            throw new AppException("TOKEN_UNAUTHORIZED", "Token không hợp lệ", HttpStatus.UNAUTHORIZED);
        }

        String username = jwtService.extractUsername(refreshToken);
        String refreshJti = jwtService.extractClaim(refreshToken, Claims::getId);
        String keyRefreshRedis = "refresh:" + username;

        String storedJti = stringRedisTemplate.opsForValue().getAndDelete(keyRefreshRedis);
        if (!refreshJti.equals(storedJti)) {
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
            keyRefreshRedis,
            jwtService.extractClaim(newRefreshToken, Claims::getId),
            Duration.ofMillis(jwtConfig.getRefreshTokenExpirationMs())
        );

        return new RefreshResponse(newAccessToken, newRefreshToken);
    }

    public void changePassword(Long userId, ChangePasswordRequest request){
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

        stringRedisTemplate.delete("refresh:" + user.getUsername());
    }

}
