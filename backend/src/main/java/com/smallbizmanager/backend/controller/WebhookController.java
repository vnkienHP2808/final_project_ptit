package com.smallbizmanager.backend.controller;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.SePayWebhookRequest;
import com.smallbizmanager.backend.dto.response.SePayResponse;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.service.BankWebhookService;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.ObjectMapper;

import org.springframework.http.HttpStatus;

@RestController
@RequestMapping("/api/webhooks")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class WebhookController {

    BankWebhookService bankWebhookService;
    ObjectMapper objectMapper;

    @PostMapping("/payments")
    public ResponseEntity<SePayResponse> handlePayments(
            @RequestBody(required = false) String rawBody,
            @RequestHeader(value = "${sepay.signature-header:X-SePay-Signature}", required = false) String signature,
            @RequestHeader(value = "X-SePay-Timestamp", required = false) String timestamp
        ){

        SePayWebhookRequest payload;
        try {
            payload = objectMapper.readValue(rawBody, SePayWebhookRequest.class);
        } catch (JacksonException | IllegalArgumentException ex) {
            throw new AppException("INVALID_PAYLOAD", "Dữ liệu webhook không đúng JSON", HttpStatus.BAD_REQUEST);
        }

        bankWebhookService.handle(rawBody, signature, timestamp, payload);
        return ResponseEntity.status(HttpStatus.OK).body(new SePayResponse(true));
    }
}
