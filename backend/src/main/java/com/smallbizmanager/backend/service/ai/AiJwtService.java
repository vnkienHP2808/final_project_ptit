package com.smallbizmanager.backend.service.ai;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import com.smallbizmanager.backend.security.CustomUserDetails;

import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import lombok.AccessLevel;
import lombok.experimental.FieldDefaults;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class AiJwtService {

    byte[] secret;
    String issuer;
    long ttlSeconds;
    long clockSkewSeconds;

    public AiJwtService(
            @Value("${ai.internal-jwt.secret:}") String secret,
            @Value("${ai.internal-jwt.issuer:spring-boot}") String issuer,
            @Value("${ai.internal-jwt.ttl-seconds:300}") long ttlSeconds,
            @Value("${ai.internal-jwt.clock-skew-seconds:30}") long clockSkewSeconds) {
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        this.issuer = issuer;
        this.ttlSeconds = ttlSeconds;
        this.clockSkewSeconds = clockSkewSeconds;
    }

    public String issue(CustomUserDetails user) {
        if (user == null || user.getUserId() == null) {
            throw new IllegalStateException("Không xác định được người dùng để ký JWT nội bộ");
        }
        // Lazy: app vẫn start khi chưa cấu hình secret, chỉ lỗi ở lần gọi AI đầu tiên
        if (secret.length < 32) {
            throw new IllegalStateException("INTERNAL_JWT_SECRET phải có ít nhất 32 byte (hiện " + secret.length + " byte)");
        }

        Instant now = Instant.now();
        return Jwts.builder()
                .issuer(issuer)
                .subject(String.valueOf(user.getUserId()))
                .claim("roles", List.copyOf(user.getRoleCodes()))
                .issuedAt(Date.from(now.minusSeconds(clockSkewSeconds))) // AI không có leeway cho iat
                .expiration(Date.from(now.plusSeconds(ttlSeconds)))
                .signWith(Keys.hmacShaKeyFor(secret), Jwts.SIG.HS256)
                .compact();
    }
}