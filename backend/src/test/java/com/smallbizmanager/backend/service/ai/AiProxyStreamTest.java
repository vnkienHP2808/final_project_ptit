package com.smallbizmanager.backend.service.ai;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.web.client.RestClient;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// POST /api/ai/chat/stream: từng sự kiện tới trình duyệt ngay khi AI gửi, không đợi AI xong
class AiProxyStreamTest {

    static final String PROGRESS = "event: progress\ndata: {\"stage\": \"understanding\"}\n\n";
    static final String RESULT = "event: result\ndata: {\"answer\": \"A\"}\n\n";

    HttpServer server;

    @AfterEach
    void stop() {
        if (server != null) {
            server.stop(0);
        }
    }

    AiProxyService proxy(String baseUrl) {
        AiJwtService jwt = mock(AiJwtService.class);
        when(jwt.issue(any())).thenReturn("internal-token");
        ObjectMapper mapper = JsonMapper.builder().build();
        RestClient client = RestClient.create(baseUrl);
        return new AiProxyService(jwt, new AiRoutePolicy(), new AiResponseMapper(mapper),
                new AiRestClients(client, client, client, baseUrl), mapper);
    }

    String start(com.sun.net.httpserver.HttpHandler handler) throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/ai/chat/stream", handler);
        server.start();
        return "http://127.0.0.1:" + server.getAddress().getPort();
    }

    MockHttpServletRequest request() {
        MockHttpServletRequest request = new MockHttpServletRequest("POST", "/api/ai/chat/stream");
        request.setContentType("application/json");
        request.setContent("{\"session_id\":\"s\",\"question\":\"Q\"}".getBytes(StandardCharsets.UTF_8));
        request.addHeader("Idempotency-Key", "k1");
        return request;
    }

    static void send(HttpExchange exchange, int status, String type, String body) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", type);
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    @Test
    void eachEventReachesTheBrowserBeforeTheAnswerIsDone() throws Exception {
        CountDownLatch seen = new CountDownLatch(1);
        AtomicReference<String> auth = new AtomicReference<>();
        AtomicReference<String> key = new AtomicReference<>();
        String base = start(exchange -> {
            auth.set(exchange.getRequestHeaders().getFirst("Authorization"));
            key.set(exchange.getRequestHeaders().getFirst("Idempotency-Key"));
            exchange.getResponseHeaders().set("Content-Type", "text/event-stream; charset=utf-8");
            exchange.sendResponseHeaders(200, 0);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(PROGRESS.getBytes(StandardCharsets.UTF_8));
                out.flush();
                // AI chỉ gửi kết quả sau khi phía trình duyệt đã thấy giai đoạn đầu
                seen.await(5, TimeUnit.SECONDS);
                out.write(RESULT.getBytes(StandardCharsets.UTF_8));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
        MockHttpServletResponse response = new MockHttpServletResponse();
        AiProxyService service = proxy(base);
        Thread call = new Thread(() -> {
            try {
                service.stream(request(), response, null);
            } catch (IOException ex) {
                throw new IllegalStateException(ex);
            }
        });
        call.start();
        long deadline = System.currentTimeMillis() + 5000;
        while (!response.getContentAsString().contains("understanding") && System.currentTimeMillis() < deadline) {
            Thread.sleep(20);
        }
        assertThat(response.getContentAsString()).isEqualTo(PROGRESS);
        seen.countDown();
        call.join(5000);

        assertThat(response.getStatus()).isEqualTo(200);
        assertThat(response.getContentType()).startsWith("text/event-stream");
        assertThat(response.getHeader("X-Accel-Buffering")).isEqualTo("no");
        assertThat(response.getHeader("Cache-Control")).isEqualTo("no-cache");
        assertThat(response.getContentAsString()).isEqualTo(PROGRESS + RESULT);
        assertThat(auth.get()).isEqualTo("Bearer internal-token");
        assertThat(key.get()).isEqualTo("k1");
    }

    @Test
    void anErrorBeforeTheStreamKeepsItsStatusAndBody() throws Exception {
        String body = "{\"code\":\"session_busy\",\"detail\":\"Phiên chat đang xử lý một câu hỏi khác\"}";
        String base = start(exchange -> send(exchange, 409, "application/json", body));
        MockHttpServletResponse response = new MockHttpServletResponse();
        proxy(base).stream(request(), response, null);
        assertThat(response.getStatus()).isEqualTo(409);
        assertThat(response.getContentAsString(StandardCharsets.UTF_8)).isEqualTo(body);
    }

    @Test
    void anUnreachableAiServiceIsA503() throws Exception {
        String base = start(exchange -> send(exchange, 200, "text/event-stream", ""));
        server.stop(0);
        server = null;
        MockHttpServletResponse response = new MockHttpServletResponse();
        proxy(base).stream(request(), response, null);
        assertThat(response.getStatus()).isEqualTo(503);
        assertThat(response.getContentAsString()).contains("ai_unavailable");
    }
}
