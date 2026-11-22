package com.smallbizmanager.backend.service.ai.action;

import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.util.StreamUtils;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;

import com.smallbizmanager.backend.config.AiActionProperties;
import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;
import com.smallbizmanager.backend.service.ai.AiResponseMapper;

import lombok.extern.slf4j.Slf4j;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.node.ObjectNode;

// Hành động agent đề xuất (spec AI 2026-11-21-agent-confirmed-actions §4.1). AI không ghi ERP: Java hỏi AI loại thao
// tác, kiểm quyền theo ai.actions.roles, claim (mỗi đề xuất chỉ giao một lần), ghi ERP qua executor rồi báo kết quả.
@Slf4j
@Service
public class AiActionService {

    static final Map<String, Map<ActionOutcome.Result, String>> OUTCOMES = Map.of(
            "apply", Map.of(ActionOutcome.Result.DONE, "applied", ActionOutcome.Result.STALE, "stale",
                    ActionOutcome.Result.FAILED, "failed"),
            "undo", Map.of(ActionOutcome.Result.DONE, "undone", ActionOutcome.Result.STALE, "undo_stale",
                    ActionOutcome.Result.FAILED, "undo_failed"));
    static final Map<String, String> STATUS_OF = Map.of("applied", "applied", "stale", "stale", "failed", "failed",
            "undone", "undone", "undo_stale", "applied", "undo_failed", "applied");

    final AiJwtService aiJwtService;
    final AiResponseMapper aiResponseMapper;
    final AiRestClients aiRestClients;
    final ObjectMapper objectMapper;
    final AiActionProperties properties;
    final Map<String, AiActionExecutor> executors;

    public AiActionService(AiJwtService aiJwtService, AiResponseMapper aiResponseMapper, AiRestClients aiRestClients,
            ObjectMapper objectMapper, AiActionProperties properties, List<AiActionExecutor> executors) {
        this.aiJwtService = aiJwtService;
        this.aiResponseMapper = aiResponseMapper;
        this.aiRestClients = aiRestClients;
        this.objectMapper = objectMapper;
        this.properties = properties;
        this.executors = executors.stream().collect(Collectors.toMap(AiActionExecutor::kind, Function.identity()));
    }

    public ResponseEntity<byte[]> confirm(UUID id, CustomUserDetails user) {
        return run(id, "apply", user);
    }

    public ResponseEntity<byte[]> undo(UUID id, CustomUserDetails user) {
        return run(id, "undo", user);
    }

    record Upstream(HttpStatusCode status, HttpHeaders headers, byte[] body) {
    }

    Upstream call(HttpMethod method, String path, String token, Object body) {
        var request = aiRestClients.defaultClient().method(method)
                .uri(URI.create(aiRestClients.baseUrl() + path))
                .headers(h -> h.set(HttpHeaders.AUTHORIZATION, "Bearer " + token));
        if (body != null) {
            request = request.contentType(MediaType.APPLICATION_JSON).body(objectMapper.writeValueAsBytes(body));
        }
        return request.exchange((req, res) -> new Upstream(res.getStatusCode(), res.getHeaders(),
                StreamUtils.copyToByteArray(res.getBody())));
    }

    ResponseEntity<byte[]> run(UUID id, String op, CustomUserDetails user) {
        Set<String> roles = user == null || user.getRoleCodes() == null ? Set.of() : user.getRoleCodes();
        String token;
        try {
            token = aiJwtService.issue(user);
        } catch (IllegalStateException ex) {
            return aiResponseMapper.error(HttpStatus.INTERNAL_SERVER_ERROR, "ai_config_error", ex.getMessage());
        }
        String base = "/ai/actions/" + id;
        try {
            Upstream card = call(HttpMethod.GET, base, token, null);
            if (!card.status().is2xxSuccessful()) {
                return aiResponseMapper.passthrough(card.status(), card.headers(), card.body());
            }
            String kind = objectMapper.readTree(card.body()).get("kind").asString();
            if (!properties.allows(kind, roles)) {
                return aiResponseMapper.error(HttpStatus.FORBIDDEN, "role_forbidden",
                        "Tài khoản không có quyền thực hiện thao tác này");
            }
            AiActionExecutor executor = executors.get(kind);
            if (executor == null) {
                return aiResponseMapper.error(HttpStatus.UNPROCESSABLE_CONTENT, "unknown_action",
                        "Hệ thống chưa hỗ trợ thao tác " + kind);
            }
            Upstream claimed = call(HttpMethod.POST, base + "/claim", token, Map.of("op", op));
            if (!claimed.status().is2xxSuccessful()) {
                return aiResponseMapper.passthrough(claimed.status(), claimed.headers(), claimed.body());
            }
            JsonNode claim = objectMapper.readTree(claimed.body());
            boolean apply = "apply".equals(op);
            ActionOutcome outcome;
            try {
                outcome = executor.change(claim.get("target"), claim.get(apply ? "before" : "after"),
                        claim.get(apply ? "after" : "before"));
            } catch (RuntimeException ex) {
                log.error("Hành động {} ({}) lỗi khi ghi ERP", id, kind, ex);
                outcome = ActionOutcome.failed("Lỗi khi ghi dữ liệu, chưa có gì thay đổi");
            }
            String result = OUTCOMES.get(op).get(outcome.result());
            log.info("Hành động {} {} {}: {} (user {})", id, kind, op, result, user == null ? null : user.getUserId());
            return report(base, token, claim.get("claim_token").asString(), result, outcome.detail(), card.body());
        } catch (ResourceAccessException ex) {
            return aiResponseMapper.error(HttpStatus.SERVICE_UNAVAILABLE, "ai_unavailable",
                    "Không kết nối được AI service");
        } catch (RestClientException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_GATEWAY, "ai_bad_gateway", "AI service trả lỗi không hợp lệ");
        }
    }

    ResponseEntity<byte[]> report(String base, String token, String claimToken, String outcome, String detail,
            byte[] card) {
        Map<String, Object> body = new java.util.HashMap<>();
        body.put("claim_token", claimToken);
        body.put("outcome", outcome);
        body.put("detail", detail);
        List<Long> delays = properties.getResultRetryDelaysMs();
        for (int attempt = 0; attempt <= delays.size(); attempt++) {
            try {
                Upstream reported = call(HttpMethod.POST, base + "/result", token, body);
                if (reported.status().is2xxSuccessful()) {
                    return ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON).body(reported.body());
                }
            } catch (RestClientException ex) {
                log.warn("Báo kết quả hành động cho AI lỗi (lần {}): {}", attempt + 1, ex.getMessage());
            }
            if (attempt < delays.size()) {
                sleep(delays.get(attempt));
            }
        }
        // ERP đã xử lý; AI còn "đang xử lý" tới khi hết lease, lần bấm sau tự khớp (hiện tại = after)
        log.warn("Không báo được kết quả {} cho AI ({}), trả kết quả ERP cho người dùng", outcome, base);
        ObjectNode local = (ObjectNode) objectMapper.readTree(card);
        local.put("status", STATUS_OF.get(outcome));
        local.put("result_detail", detail);
        local.put("sync_pending", true);
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON).body(objectMapper.writeValueAsBytes(local));
    }

    static void sleep(long millis) {
        if (millis <= 0) {
            return;
        }
        try {
            Thread.sleep(millis);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}
