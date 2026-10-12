package com.smallbizmanager.backend.config;

import org.springframework.cache.Cache;
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

import lombok.extern.slf4j.Slf4j;

// Cache dashboard chỉ để load nhanh, không được để nó làm sập API: đọc/ghi lỗi
// (ví dụ entry cũ khác shape sau khi đổi DTO) thì bỏ qua, tính lại từ DB cho lành.
@Configuration
@Slf4j
public class DashboardCacheConfig implements CachingConfigurer {

    @Override
    public CacheErrorHandler errorHandler() {
        return new CacheErrorHandler() {
            @Override
            public void handleCacheGetError(RuntimeException e, Cache cache, Object key) {
                log.warn("Bỏ qua cache {} key={} (tính lại từ DB): {}", cache.getName(), key, e.getMessage());
            }

            @Override
            public void handleCachePutError(RuntimeException e, Cache cache, Object key, Object value) {
                log.warn("Ghi cache {} key={} thất bại: {}", cache.getName(), key, e.getMessage());
            }

            @Override
            public void handleCacheEvictError(RuntimeException e, Cache cache, Object key) {
                log.warn("Xóa cache {} key={} thất bại: {}", cache.getName(), key, e.getMessage());
            }

            @Override
            public void handleCacheClearError(RuntimeException e, Cache cache) {
                log.warn("Xóa cache {} thất bại: {}", cache.getName(), e.getMessage());
            }
        };
    }
}
