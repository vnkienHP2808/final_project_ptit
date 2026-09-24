package com.smallbizmanager.backend.util;

import java.time.Duration;
import java.util.Date;

import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.service.JwtService;

import io.jsonwebtoken.Claims;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Component
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@Slf4j
public class JwtUtil {

    JwtService jwtService;
    StringRedisTemplate stringRedisTemplate;

    public void storeRefreshToken(String username, String jti, long ttlMillis) {
        stringRedisTemplate.opsForValue().set(
            refreshKey(username, jti),
            "1",
            Duration.ofMillis(ttlMillis)
        );
    }

    public boolean consumeRefreshToken(String username, String jti) {
        String stored = stringRedisTemplate.opsForValue().getAndDelete(refreshKey(username, jti));
        return "1".equals(stored);
    }

    public void blacklistAccessToken(String accessToken) {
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
            log.debug("Bỏ qua access token: {}", ex.getMessage());
        }
    }

    public void revokeRefreshToken(String refreshToken) {
        try {
            if (refreshToken == null || refreshToken.isBlank()) {
                return;
            }
            String username = jwtService.extractUsername(refreshToken);
            String jti = jwtService.extractClaim(refreshToken, Claims::getId);
            stringRedisTemplate.delete(refreshKey(username, jti));

        } catch (Exception ex) {
            log.debug("Bỏ qua refresh token: {}", ex.getMessage());
        }
    }
    
    public void deleteAllRefreshTokens(String username) {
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

    private String refreshKey(String username, String jti) {
        return "refresh:" + username + ":" + jti;
    }
}
