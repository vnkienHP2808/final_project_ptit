package com.smallbizmanager.backend.service.ai;

import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Set;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.dto.response.AiErrorResponse;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import tools.jackson.databind.ObjectMapper;

@Component
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class AiResponseMapper {

    static final Set<String> FORWARDED_HEADERS = Set.of("content-type", "server-timing", "cache-control");

    ObjectMapper objectMapper;

    public ResponseEntity<byte[]> passthrough(HttpStatusCode status, HttpHeaders upstream, byte[] body) {
        HttpHeaders headers = new HttpHeaders();
        if (upstream != null) {
            upstream.forEach((name, values) -> {
                if (name != null && FORWARDED_HEADERS.contains(name.toLowerCase(Locale.ROOT))) {
                    headers.put(name, values);
                }
            });
        }

        boolean empty = body == null || body.length == 0;
        MediaType contentType = headers.getContentType();
        boolean json = contentType == null
                || contentType.isCompatibleWith(MediaType.APPLICATION_JSON)
                || (contentType.getSubtype() != null && contentType.getSubtype().endsWith("+json"));

        if (!json && status.is5xxServerError()) {
            return error(HttpStatus.BAD_GATEWAY, "ai_unavailable",
                    "AI service trả lỗi không phải JSON");
        }
        if (status.value() == 204 || empty) {
            return ResponseEntity.status(status).headers(headers).build();
        }
        return ResponseEntity.status(status).headers(headers).body(body);
    }

    public ResponseEntity<byte[]> error(HttpStatus status, String code, String detail) {
        byte[] body;
        try {
            body = objectMapper.writeValueAsBytes(new AiErrorResponse(code, detail));
        } catch (Exception ex) {
            body = ("{\"code\":\"" + code + "\",\"detail\":\"AI service error\"}")
                    .getBytes(StandardCharsets.UTF_8);
        }
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body);
    }
}
