package com.smallbizmanager.backend.config;

import java.nio.charset.StandardCharsets;

import javax.crypto.SecretKey;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.exception.AppException;

import io.jsonwebtoken.security.Keys;
import lombok.AccessLevel;
import lombok.Getter;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Getter
@Setter
@Configuration
@FieldDefaults(level = AccessLevel.PRIVATE)
public class JwtConfig {

    @Value("${jwt.secret:toilavunhankientoilavunhankienhehe}")
    String secret;

    @Value("${jwt.access-token-expiration-ms:900000}")
    long accessTokenExpirationMs = 900000L;

    @Value("${jwt.refresh-token-expiration-ms:604800000}")
    long refreshTokenExpirationMs = 604800000L;

    // tạo khóa ký
    @Bean
    public SecretKey jwtSigningKey() {
        if (secret == null || secret.isBlank()) {
            throw new AppException(
                    "SECRET_IS_BLANK",
                    "Chưa cấu hình secret. Tiến hành cấu hình biến môi trường",
                    HttpStatus.NOT_ACCEPTABLE);
        }
        byte[] keyBytes = secret.getBytes(StandardCharsets.UTF_8);
        if (keyBytes.length < 32) {
            throw new AppException(
                    "LENGTH_SECRET_INVALID",
                    "Độ dài secret chưa hợp lệ (< 32 ký tự)",
                    HttpStatus.NOT_ACCEPTABLE);
        }
        return Keys.hmacShaKeyFor(keyBytes);
    }
}
