package com.smallbizmanager.backend.service.ai;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Set;

import org.springframework.http.HttpMethod;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.enums.Group;

// chặn sớm, nhưng AI service vẫn là quyết định cuối
@Component
public class AiRoutePolicy {

    // set rỗng = mọi principal đã xác thực
    private static final Set<String> ANY = Set.of();
    private static final Set<String> REVIEWERS = Set.of("TAX_REVIEWER", "OWNER");
    private static final Set<String> TAX_ROLES = Set.of("ACCOUNTANT", "OWNER");
    private static final Set<String> OWNER_ONLY = Set.of("OWNER");

    // Decode once at the policy boundary (the AI side decodes the same way), keeping '+' literal, then lowercase.
    private static String normalize(String path) {
        if (path == null || path.isBlank()) {
            return "/";
        }
        return URLDecoder.decode(path.replace("+", "%2B"), StandardCharsets.UTF_8).toLowerCase(Locale.ROOT);
    }

    public Group groupOf(String method, String path) {
        String normalized;
        try {
            normalized = normalize(path);
        } catch (IllegalArgumentException e) {
            return null;
        }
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
        if (normalized.startsWith("/actions")) {
            return Group.CHAT;
        }
        if (normalized.startsWith("/jobs")) {
            return Group.JOBS;
        }
        // route lạ -> để AI trả 404
        return null;
    }

    public boolean isAllowed(String method, String path, Set<String> roleCodes) {
        // Allow-list under /actions: claim/result are called only by AiActionService, and a deny-list is bypassable
        // with percent-encoding (the AI side decodes); '%' can never match these patterns.
        String normalized;
        try {
            normalized = normalize(path);
        } catch (IllegalArgumentException e) {
            return false;
        }
        // Nhập sản phẩm (spec AI 2026-11-27-product-import §10): chỉ Java gọi (AiColumnMapper), FE không gọi thẳng
        if (normalized.startsWith("/product-import")) {
            return false;
        }
        if (normalized.startsWith("/actions")) {
            boolean get = HttpMethod.GET.matches(method == null ? "" : method.toUpperCase(Locale.ROOT));
            boolean post = HttpMethod.POST.matches(method == null ? "" : method.toUpperCase(Locale.ROOT));
            return (get && normalized.matches("^/actions/[0-9a-f-]{36}/?$"))
                    || (post && normalized.matches("^/actions/[0-9a-f-]{36}/dismiss/?$"));
        }
        Group group = groupOf(method, path);
        if (group == null) {
            return true;
        }

        Set<String> allowed = switch (group) {
            case CHAT, JOBS, LEGAL_READ -> ANY;
            case CHAT_REVIEW, LEGAL_WRITE -> REVIEWERS;
            case TAX -> TAX_ROLES;
            case ADMIN_USAGE -> OWNER_ONLY;
        };

        if (allowed.isEmpty()) {
            return true;
        }
        return roleCodes != null && roleCodes.stream().anyMatch(allowed::contains);
    }
}
