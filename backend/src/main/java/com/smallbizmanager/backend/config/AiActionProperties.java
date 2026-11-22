package com.smallbizmanager.backend.config;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

import lombok.Getter;
import lombok.Setter;

// ai.actions.*: vai trò được xác nhận từng loại thao tác agent đề xuất; không viết cứng trong code
@Getter
@Setter
@Component
@ConfigurationProperties(prefix = "ai.actions")
public class AiActionProperties {

    private Map<String, List<String>> roles = new LinkedHashMap<>();
    private List<Long> resultRetryDelaysMs = List.of(500L, 1000L, 2000L);

    public boolean allows(String kind, Set<String> roleCodes) {
        List<String> allowed = roles.getOrDefault(kind, List.of());
        return roleCodes != null && roleCodes.stream().anyMatch(allowed::contains);
    }
}
