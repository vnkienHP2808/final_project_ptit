package com.smallbizmanager.backend.service.ai;

import java.util.Locale;
import java.util.Set;

import org.springframework.http.HttpMethod;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.enums.Group;

// Bảng policy P0.5: Java chặn sớm theo role để FE ẩn nút, nhưng AI vẫn là nơi
// quyết định cuối. Path ở đây là phần sau /ai (ví dụ "/chat/sessions").
@Component
public class AiRoutePolicy {

    // Set rỗng = mọi principal đã xác thực.
    private static final Set<String> ANY = Set.of();
    private static final Set<String> REVIEWERS = Set.of("TAX_REVIEWER", "OWNER");
    private static final Set<String> TAX_ROLES = Set.of("ACCOUNTANT", "OWNER");
    private static final Set<String> FORECAST_ROLES = Set.of("WAREHOUSE_STAFF", "ACCOUNTANT", "OWNER");
    private static final Set<String> OWNER_ONLY = Set.of("OWNER");

    public Group groupOf(String method, String path) {
        String normalized = path == null || path.isBlank() ? "/" : path.toLowerCase(Locale.ROOT);
        boolean read = HttpMethod.GET.matches(method) || HttpMethod.HEAD.matches(method);

        // 2 route chat đặc biệt phải xét trước nhóm /chat chung.
        if (normalized.startsWith("/chat/review-queue")
                || normalized.matches("^/chat/[^/]+/expert-review/?$")) {
            return Group.CHAT_REVIEW;
        }
        if (normalized.startsWith("/chat")) {
            return Group.CHAT;
        }
        if (normalized.startsWith("/admin/usage")) {
            return Group.ADMIN_USAGE;
        }
        if (normalized.startsWith("/admin/audit")) {
            return Group.LEGAL_READ;
        }
        if (normalized.startsWith("/documents") || normalized.startsWith("/calculators")) {
            return read ? Group.LEGAL_READ : Group.LEGAL_WRITE;
        }
        if (normalized.startsWith("/tax") || normalized.startsWith("/alerts")) {
            return Group.TAX;
        }
        if (normalized.startsWith("/forecast") || normalized.startsWith("/suggestions")) {
            return Group.FORECAST;
        }
        if (normalized.startsWith("/jobs")) {
            return Group.JOBS;
        }
        // route lạ -> để AI trả 404
        return null;
    }

    public boolean isAllowed(String method, String path, Set<String> roleCodes) {
        Group group = groupOf(method, path);
        if (group == null) {
            return true;
        }

        Set<String> allowed = switch (group) {
            case CHAT, JOBS, LEGAL_READ -> ANY;
            case CHAT_REVIEW, LEGAL_WRITE -> REVIEWERS;
            case TAX -> TAX_ROLES;
            case FORECAST -> FORECAST_ROLES;
            case ADMIN_USAGE -> OWNER_ONLY;
        };

        if (allowed.isEmpty()) {
            return true;
        }
        return roleCodes != null && roleCodes.stream().anyMatch(allowed::contains);
    }
}
