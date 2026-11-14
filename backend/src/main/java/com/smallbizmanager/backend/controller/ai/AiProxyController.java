package com.smallbizmanager.backend.controller.ai;

import java.io.IOException;

import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiProxyService;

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

    // Stream tiến trình câu trả lời: ghi thẳng vào response, không gom body như /**
    @PostMapping("/chat/stream")
    public void stream(
            HttpServletRequest request,
            HttpServletResponse response,
            @AuthenticationPrincipal CustomUserDetails user) throws IOException {
        aiProxyService.stream(request, response, user);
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
