package com.smallbizmanager.backend.scheduler;

import java.net.URI;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.MediaType;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;

import lombok.extern.slf4j.Slf4j;
import tools.jackson.databind.JsonNode;

// Luồng 2: định kỳ xếp job tax_scan ở AI (quét thuế suất GTGT mọi sản phẩm). AI chỉ đọc ERP và tạo cảnh báo;
// kế toán trả lời trên trang Cảnh báo thuế. Bật bằng ai.tax-scan.enabled; job chạy dưới tài khoản run-as-username
// (OWNER hoặc ACCOUNTANT) để AI ghi created_by và kiểm quyền như một người dùng thật.
@Slf4j
@Component
@ConditionalOnProperty(name = "ai.tax-scan.enabled", havingValue = "true")
public class TaxScanSchedule {

    final AiJwtService aiJwtService;
    final AiRestClients aiRestClients;
    final UserDetailsService userDetailsService;
    final String runAsUsername;

    public TaxScanSchedule(
            AiJwtService aiJwtService,
            AiRestClients aiRestClients,
            UserDetailsService userDetailsService,
            @Value("${ai.tax-scan.run-as-username:}") String runAsUsername) {
        this.aiJwtService = aiJwtService;
        this.aiRestClients = aiRestClients;
        this.userDetailsService = userDetailsService;
        this.runAsUsername = runAsUsername;
    }

    @Scheduled(cron = "${ai.tax-scan.cron}", zone = "${ai.tax-scan.zone}")
    public void enqueueScan() {
        if (runAsUsername == null || runAsUsername.isBlank()) {
            log.error("Bỏ qua quét thuế: chưa cấu hình ai.tax-scan.run-as-username (AI_TAX_SCAN_RUN_AS)");
            return;
        }
        try {
            CustomUserDetails user = (CustomUserDetails) userDetailsService.loadUserByUsername(runAsUsername);
            String token = aiJwtService.issue(user);
            JsonNode created = aiRestClients.defaultClient().post()
                    .uri(URI.create(aiRestClients.baseUrl() + "/ai/tax/scan"))
                    .header("Authorization", "Bearer " + token)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(Map.of())
                    .retrieve()
                    .body(JsonNode.class);
            log.info("Đã xếp job quét thuế {}", created == null ? null : created.path("job_id").asString());
        } catch (RuntimeException ex) {
            // Lần sau vẫn chạy theo lịch; lỗi ghi log để tra (AI tắt, sai secret, tài khoản không có quyền thuế).
            log.error("Không xếp được job quét thuế: {}", ex.getMessage());
        }
    }
}
