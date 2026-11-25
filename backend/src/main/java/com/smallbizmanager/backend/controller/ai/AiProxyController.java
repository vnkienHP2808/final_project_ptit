package com.smallbizmanager.backend.controller.ai;

import java.io.IOException;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiProxyService;
import com.smallbizmanager.backend.service.ai.TaxAlertFeedbackService;
import com.smallbizmanager.backend.service.ai.action.AiActionService;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Proxy /api/ai/** -> /ai/**
@RestController
@RequestMapping("/api/ai")
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class AiProxyController {

    AiProxyService aiProxyService;
    TaxAlertFeedbackService taxAlertFeedbackService;
    AiActionService aiActionService;

    // Stream tiến trình câu trả lời: ghi thẳng vào response, không gom body như /**
    @PostMapping("/chat/stream")
    public void stream(
            HttpServletRequest request,
            HttpServletResponse response,
            @AuthenticationPrincipal CustomUserDetails user) throws IOException {
        aiProxyService.stream(request, response, user);
    }

    // Trả lời cảnh báo thuế: AI ghi nhận, Java áp loại thuế vào sản phẩm (không qua proxy chung bên dưới)
    @PostMapping("/alerts/{alertId}/feedback")
    public ResponseEntity<byte[]> alertFeedback(
            @PathVariable("alertId") UUID alertId,
            @RequestBody(required = false) byte[] body,
            @AuthenticationPrincipal CustomUserDetails user) {
        return taxAlertFeedbackService.feedback(alertId, body, user);
    }

    // Hành động agent đề xuất: Java ghi ERP khi người dùng xác nhận (không qua proxy chung)
    @PostMapping("/actions/{actionId}/confirm")
    public ResponseEntity<byte[]> confirmAction(@PathVariable("actionId") UUID actionId,
            @AuthenticationPrincipal CustomUserDetails user) {
        return aiActionService.confirm(actionId, user);
    }

    @PostMapping("/actions/{actionId}/undo")
    public ResponseEntity<byte[]> undoAction(@PathVariable("actionId") UUID actionId,
            @AuthenticationPrincipal CustomUserDetails user) {
        return aiActionService.undo(actionId, user);
    }

    @RequestMapping(value = "/**", method = {
            RequestMethod.GET,
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH,
            RequestMethod.DELETE
    })
    public ResponseEntity<byte[]> proxy(
            HttpServletRequest request,
            @AuthenticationPrincipal CustomUserDetails user) {
        return aiProxyService.forward(request, user);
    }
}
