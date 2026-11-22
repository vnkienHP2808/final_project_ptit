package com.smallbizmanager.backend.service.ai;

import java.net.URI;
import java.util.Set;
import java.util.UUID;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.util.StreamUtils;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.node.ObjectNode;

// POST /api/ai/alerts/{id}/feedback (Luồng 2): ghi câu trả lời của kế toán ở AI, rồi áp loại thuế AI trả về ("apply")
// vào sản phẩm. Route này không đi qua proxy chung, nên không có cách ghi nhận cảnh báo mà bỏ qua bước áp.
@Slf4j
@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class TaxAlertFeedbackService {

    static final String AI_PATH = "/ai/alerts/%s/feedback";

    AiJwtService aiJwtService;
    AiRoutePolicy aiRoutePolicy;
    AiResponseMapper aiResponseMapper;
    AiRestClients aiRestClients;
    ObjectMapper objectMapper;
    ProductTaxApplier productTaxApplier;

    public ResponseEntity<byte[]> feedback(UUID alertId, byte[] body, CustomUserDetails user) {
        Set<String> roles = user == null || user.getRoleCodes() == null ? Set.of() : user.getRoleCodes();
        String path = "/alerts/" + alertId + "/feedback";
        if (!aiRoutePolicy.isAllowed("POST", path, roles)) {
            return aiResponseMapper.error(HttpStatus.FORBIDDEN, "role_forbidden",
                    "Tài khoản không có quyền trả lời cảnh báo thuế");
        }

        // Loại thuế chọn tay phải có thật trước khi AI đóng cảnh báo, nếu không cảnh báo đóng mà không áp được gì.
        JsonNode request;
        try {
            request = body == null || body.length == 0 ? null : objectMapper.readTree(body);
        } catch (RuntimeException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_REQUEST, "invalid_input", "Body phải là JSON");
        }
        JsonNode chosen = request == null ? null : request.get("chosen_tax_category_id");
        if (chosen != null && chosen.canConvertToLong() && !productTaxApplier.taxCategoryExists(chosen.asLong())) {
            return aiResponseMapper.error(HttpStatus.UNPROCESSABLE_CONTENT, "unknown_tax_category",
                    "Loại thuế #" + chosen.asLong() + " không có trong hệ thống");
        }

        String token;
        try {
            token = aiJwtService.issue(user);
        } catch (IllegalStateException ex) {
            log.error("Không ký được JWT nội bộ cho AI: {}", ex.getMessage());
            return aiResponseMapper.error(HttpStatus.INTERNAL_SERVER_ERROR, "ai_config_error", ex.getMessage());
        }

        Upstream upstream;
        try {
            upstream = aiRestClients.defaultClient().post()
                    .uri(URI.create(aiRestClients.baseUrl() + AI_PATH.formatted(alertId)))
                    .headers(headers -> headers.set(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(body == null ? new byte[0] : body)
                    .exchange((req, res) -> new Upstream(res.getStatusCode(), res.getHeaders(),
                            StreamUtils.copyToByteArray(res.getBody())));
        } catch (ResourceAccessException ex) {
            return aiResponseMapper.error(HttpStatus.SERVICE_UNAVAILABLE, "ai_unavailable",
                    "Không kết nối được AI service");
        } catch (RestClientException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_GATEWAY, "ai_bad_gateway",
                    "AI service trả lỗi không hợp lệ");
        }
        if (!upstream.status().is2xxSuccessful()) {
            return aiResponseMapper.passthrough(upstream.status(), upstream.headers(), upstream.body());
        }

        ObjectNode result;
        try {
            result = (ObjectNode) objectMapper.readTree(upstream.body());
        } catch (RuntimeException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_GATEWAY, "ai_bad_gateway",
                    "AI service trả lỗi không hợp lệ");
        }
        JsonNode apply = result.get("apply");
        if (apply == null || !apply.isObject()) {
            result.put("applied", false);
        } else {
            long productId = apply.get("product_id").asLong();
            long taxCategoryId = apply.get("tax_category_id").asLong();
            // Cảnh báo đã đóng ở AI: không áp được thì báo rõ để người dùng sửa tay, không giả là đã áp.
            String problem = productTaxApplier.apply(productId, taxCategoryId);
            result.put("applied", problem == null);
            if (problem != null) {
                log.warn("Cảnh báo {} đã ghi nhận nhưng không áp được loại thuế: {}", alertId, problem);
                result.put("apply_error", problem);
            } else {
                log.info("Cảnh báo {}: sản phẩm {} -> loại thuế {} (user {})", alertId, productId, taxCategoryId,
                        user == null ? null : user.getUserId());
            }
        }
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON)
                .body(objectMapper.writeValueAsBytes(result));
    }

    record Upstream(HttpStatusCode status, HttpHeaders headers, byte[] body) {
    }
}
