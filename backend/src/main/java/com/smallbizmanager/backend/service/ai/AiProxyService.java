package com.smallbizmanager.backend.service.ai;

import java.io.IOException;
import java.io.InputStream;
import java.io.InterruptedIOException;
import java.io.OutputStream;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.net.http.HttpTimeoutException;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.stereotype.Service;
import org.springframework.util.MultiValueMap;
import org.springframework.util.StreamUtils;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.multipart.MultipartHttpServletRequest;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

// chuyển request /api/ai/** -> /ai/**
// không parse body JSON: chuyển nguyên bytes để giữ đúng schema của AI
@Slf4j
@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class AiProxyService {

    static final String API_PREFIX = "/api/ai";
    static final String AI_PREFIX = "/ai";
    static final String IDEMPOTENCY_HEADER = "Idempotency-Key";
    static final String CHAT_PATH = "/chat";

    static final String CHAT_LOG = """
            AI chat {}
              session = {}
              message = {}
              status  = {}
              error   = {}
              code    = {}
              trace   = {}
              timing  = {}
              user    = {}""";

    AiJwtService aiJwtService;
    AiRoutePolicy aiRoutePolicy;
    AiResponseMapper aiResponseMapper;
    AiRestClients aiRestClients;
    ObjectMapper objectMapper;

    public ResponseEntity<byte[]> forward(HttpServletRequest request, CustomUserDetails user) {
        String path = resolvePath(request);
        String method = request.getMethod();
        Set<String> roles = user == null || user.getRoleCodes() == null ? Set.of() : user.getRoleCodes();

        if (!aiRoutePolicy.isAllowed(method, path, roles)) {
            return aiResponseMapper.error(HttpStatus.FORBIDDEN, "role_forbidden", "Tài khoản không có quyền gọi " + method + " " + path);
        }

        String token;
        try {
            token = aiJwtService.issue(user);
        } catch (IllegalStateException ex) {
            log.error("Không ký được JWT nội bộ cho AI: {}", ex.getMessage());
            return aiResponseMapper.error(HttpStatus.INTERNAL_SERVER_ERROR, "ai_config_error", ex.getMessage());
        }

        boolean multipart = request instanceof MultipartHttpServletRequest;
        RestClient client = selectClient(path, multipart);
        URI uri = buildUri(request, path);

        try {
            RestClient.RequestBodySpec spec = client.method(HttpMethod.valueOf(method))
                    .uri(uri)
                    .headers(headers -> {
                        // ký dùng token nội bộ
                        headers.set(HttpHeaders.AUTHORIZATION, "Bearer " + token);
                        String idempotencyKey = request.getHeader(IDEMPOTENCY_HEADER);
                        if (idempotencyKey != null && !idempotencyKey.isBlank()) {
                            headers.set(IDEMPOTENCY_HEADER, idempotencyKey);
                        }
                    });

            if (multipart) {
                spec.contentType(MediaType.MULTIPART_FORM_DATA)
                        .body(buildMultipartBody((MultipartHttpServletRequest) request));
            } else {
                byte[] body = readAll(request.getInputStream());
                String contentType = request.getContentType();
                if (contentType != null && !contentType.isBlank()) {
                    spec.contentType(MediaType.parseMediaType(contentType));
                }
                if (body.length > 0) {
                    spec.body(body);
                }
            }

            boolean chat = isChat(method, path);
            ResponseEntity<byte[]> response = spec.exchange((clientRequest, clientResponse) -> {
                byte[] responseBody = readAll(clientResponse.getBody());
                if (chat) {
                    logChat(user, clientResponse.getStatusCode(), clientResponse.getHeaders(), responseBody);
                }
                return aiResponseMapper.passthrough(
                        clientResponse.getStatusCode(),
                        clientResponse.getHeaders(),
                        responseBody);
            });

            return response;
        } catch (ResourceAccessException ex) {
            if (isTimeout(ex)) {
                return aiResponseMapper.error(HttpStatus.GATEWAY_TIMEOUT, "ai_timeout",
                        "AI service xử lý quá lâu, vui lòng thử lại");
            }
            return aiResponseMapper.error(HttpStatus.SERVICE_UNAVAILABLE, "ai_unavailable",
                    "Không kết nối được AI service");
        } catch (RestClientException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_GATEWAY, "ai_bad_gateway",
                    "AI service trả lỗi không hợp lệ");
        } catch (IllegalArgumentException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_REQUEST, "invalid_input", ex.getMessage());
        } catch (IOException ex) {
            return aiResponseMapper.error(HttpStatus.BAD_REQUEST, "invalid_input",
                    "Không đọc được dữ liệu gửi lên");
        }
    }

    // POST /api/ai/chat/stream: AI gửi từng giai đoạn rồi câu trả lời (text/event-stream).
    // Chép từng đoạn byte và flush ngay; không đọc hết body như forward(), nếu không trình duyệt chỉ nhận lúc cuối.
    // Lỗi trả về trước khi stream (4xx JSON) đi qua passthrough như mọi route khác.
    public void stream(HttpServletRequest request, HttpServletResponse response, CustomUserDetails user)
            throws IOException {
        String path = resolvePath(request);
        String method = request.getMethod();
        Set<String> roles = user == null || user.getRoleCodes() == null ? Set.of() : user.getRoleCodes();
        if (!aiRoutePolicy.isAllowed(method, path, roles)) {
            write(response, aiResponseMapper.error(HttpStatus.FORBIDDEN, "role_forbidden",
                    "Tài khoản không có quyền gọi " + method + " " + path));
            return;
        }
        String token;
        try {
            token = aiJwtService.issue(user);
        } catch (IllegalStateException ex) {
            log.error("Không ký được JWT nội bộ cho AI: {}", ex.getMessage());
            write(response, aiResponseMapper.error(HttpStatus.INTERNAL_SERVER_ERROR, "ai_config_error", ex.getMessage()));
            return;
        }
        byte[] body = readAll(request.getInputStream());
        long started = System.nanoTime();
        try {
            RestClient.RequestBodySpec spec = aiRestClients.chatClient().post()
                    .uri(buildUri(request, path))
                    .headers(headers -> {
                        headers.set(HttpHeaders.AUTHORIZATION, "Bearer " + token);
                        String idempotencyKey = request.getHeader(IDEMPOTENCY_HEADER);
                        if (idempotencyKey != null && !idempotencyKey.isBlank()) {
                            headers.set(IDEMPOTENCY_HEADER, idempotencyKey);
                        }
                    })
                    .contentType(MediaType.APPLICATION_JSON);
            if (body.length > 0) {
                spec.body(body);
            }
            spec.exchange((clientRequest, clientResponse) -> {
                HttpStatusCode status = clientResponse.getStatusCode();
                MediaType type = clientResponse.getHeaders().getContentType();
                if (!status.is2xxSuccessful() || type == null || !type.isCompatibleWith(MediaType.TEXT_EVENT_STREAM)) {
                    write(response, aiResponseMapper.passthrough(status, clientResponse.getHeaders(),
                            readAll(clientResponse.getBody())));
                    log.info("AI chat stream status={} user={}", status.value(), user == null ? null : user.getUserId());
                    return null;
                }
                response.setStatus(status.value());
                response.setContentType(type.toString());
                response.setHeader(HttpHeaders.CACHE_CONTROL, "no-cache");
                response.setHeader("X-Accel-Buffering", "no"); // nginx không gom lại
                try (InputStream in = clientResponse.getBody()) {
                    OutputStream out = response.getOutputStream();
                    byte[] buffer = new byte[8192];
                    int read;
                    while ((read = in.read(buffer)) != -1) {
                        out.write(buffer, 0, read);
                        out.flush();
                    }
                }
                log.info("AI chat stream status={} ms={} user={}", status.value(),
                        (System.nanoTime() - started) / 1_000_000, user == null ? null : user.getUserId());
                return null;
            }, true);
        } catch (ResourceAccessException ex) {
            // Đã gửi byte cho trình duyệt thì không đổi được status nữa: chỉ cắt kết nối, FE báo lỗi kết nối.
            if (response.isCommitted()) {
                log.warn("AI chat stream bị ngắt giữa chừng: {}", ex.getMessage());
                return;
            }
            write(response, isTimeout(ex)
                    ? aiResponseMapper.error(HttpStatus.GATEWAY_TIMEOUT, "ai_timeout", "AI service xử lý quá lâu, vui lòng thử lại")
                    : aiResponseMapper.error(HttpStatus.SERVICE_UNAVAILABLE, "ai_unavailable", "Không kết nối được AI service"));
        } catch (RestClientException ex) {
            if (!response.isCommitted()) {
                write(response, aiResponseMapper.error(HttpStatus.BAD_GATEWAY, "ai_bad_gateway",
                        "AI service trả lỗi không hợp lệ"));
            }
        }
    }

    private void write(HttpServletResponse response, ResponseEntity<byte[]> entity) throws IOException {
        response.setStatus(entity.getStatusCode().value());
        entity.getHeaders().forEach((name, values) -> values.forEach(value -> response.addHeader(name, value)));
        if (entity.getBody() != null) {
            response.getOutputStream().write(entity.getBody());
        }
        response.flushBuffer();
    }

    // "/api/ai/chat/sessions" -> "/chat/sessions"
    private String resolvePath(HttpServletRequest request) {
        String uri = request.getRequestURI();
        String contextPath = request.getContextPath();
        if (contextPath != null && !contextPath.isEmpty() && uri.startsWith(contextPath)) {
            uri = uri.substring(contextPath.length());
        }
        if (uri.startsWith(API_PREFIX)) {
            uri = uri.substring(API_PREFIX.length());
        }
        return uri.isEmpty() ? "/" : uri;
    }

    // dựng URI tuyệt đối để không bị encode lại query string đã encode
    private URI buildUri(HttpServletRequest request, String path) {
        StringBuilder target = new StringBuilder(aiRestClients.baseUrl())
                .append(AI_PREFIX)
                .append(path);
        String query = request.getQueryString();
        if (query != null && !query.isEmpty()) {
            target.append('?').append(query);
        }
        return URI.create(target.toString());
    }

    private RestClient selectClient(String path, boolean multipart) {
        if (multipart) {
            return aiRestClients.uploadClient();
        }
        if (path.startsWith("/chat")) {
            return aiRestClients.chatClient();
        }
        return aiRestClients.defaultClient();
    }

    private boolean isChat(String method, String path) {
        return HttpMethod.POST.matches(method) && CHAT_PATH.equals(path);
    }

    // log để tra lỗi một câu chat
    private void logChat(CustomUserDetails user, HttpStatusCode status, HttpHeaders headers, byte[] body) {
        try {
            JsonNode root = body == null || body.length == 0 ? null : objectMapper.readTree(body);
            String chatStatus = text(root, "status");
            Object[] args = {
                    status.value(),
                    text(root, "session_id"),
                    text(root, "message_id"),
                    chatStatus,
                    text(root, "error_code"),
                    text(root, "code"),
                    text(root, "trace_id"),
                    headers.getFirst("Server-Timing"),
                    user == null ? null : user.getUserId()
            };
            if (status.isError() || status.is4xxClientError() || "error".equals(chatStatus)) {
                log.warn(CHAT_LOG, args);
            } else {
                log.info(CHAT_LOG, args);
            }
        } catch (Exception ex) {
            log.debug("Không đọc được response chat để log: {}", ex.getMessage());
        }
    }

    private String text(JsonNode node, String field) {
        if (node == null) {
            return null;
        }
        JsonNode value = node.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        return value.isString() ? value.asString() : value.toString();
    }

    private byte[] readAll(InputStream in) throws IOException {
        if (in == null) {
            return new byte[0];
        }
        try (in) {
            return StreamUtils.copyToByteArray(in);
        }
    }

    // Multipart: Spring đã parse nên phải dựng lại part thay vì đọc raw stream
    // tax_types/relations đi qua dưới dạng part text chứa chuỗi JSON
    private MultiValueMap<String, HttpEntity<?>> buildMultipartBody(MultipartHttpServletRequest request) {
        MultipartBodyBuilder builder = new MultipartBodyBuilder();

        for (Map.Entry<String, List<MultipartFile>> entry : request.getMultiFileMap().entrySet()) {
            for (MultipartFile file : entry.getValue()) {
                MultipartBodyBuilder.PartBuilder part = builder.part(entry.getKey(), file.getResource());
                if (file.getOriginalFilename() != null) {
                    part.filename(file.getOriginalFilename());
                }
                if (file.getContentType() != null) {
                    part.contentType(MediaType.parseMediaType(file.getContentType()));
                }
            }
        }

        request.getParameterMap().forEach((name, values) -> {
            for (String value : values) {
                builder.part(name, value);
            }
        });

        return builder.build();
    }

    private boolean isTimeout(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof HttpTimeoutException
                    || current instanceof SocketTimeoutException
                    || current instanceof InterruptedIOException) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }
}
