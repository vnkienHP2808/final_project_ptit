package com.smallbizmanager.backend.service.ai.action;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.web.client.RestClient;

import com.smallbizmanager.backend.config.AiActionProperties;
import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;
import com.smallbizmanager.backend.service.ai.AiResponseMapper;
import com.sun.net.httpserver.HttpServer;

import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// POST /api/ai/actions/{id}/confirm|undo: hỏi AI loại thao tác, kiểm quyền, claim, ghi ERP, báo kết quả
class AiActionServiceTest {

    static final UUID ID = UUID.fromString("55555555-5555-5555-5555-555555555555");
    static final String CARD = "{\"id\":\"" + ID + "\",\"kind\":\"set_product_tax_category\",\"status\":\"proposed\"}";
    static final String CLAIM = "{\"id\":\"" + ID + "\",\"kind\":\"set_product_tax_category\",\"op\":\"apply\","
            + "\"target\":{\"product_id\":12},\"before\":{\"tax_category_id\":3},\"after\":{\"tax_category_id\":4},"
            + "\"claim_token\":\"66666666-6666-6666-6666-666666666666\"}";

    final ObjectMapper mapper = JsonMapper.builder().build();
    final AiActionExecutor executor = mock(AiActionExecutor.class);
    final Map<String, Integer> statuses = new ConcurrentHashMap<>();
    final Map<String, String> replies = new ConcurrentHashMap<>();
    final List<String> calls = new CopyOnWriteArrayList<>();
    final List<String> resultBodies = new CopyOnWriteArrayList<>();
    HttpServer server;

    @BeforeEach
    void start() throws IOException {
        when(executor.kind()).thenReturn("set_product_tax_category");
        replies.put("/ai/actions/" + ID, CARD);
        replies.put("/ai/actions/" + ID + "/claim", CLAIM);
        replies.put("/ai/actions/" + ID + "/result", "{\"id\":\"" + ID + "\",\"status\":\"applied\"}");
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/ai/actions/", exchange -> {
            String path = exchange.getRequestURI().getPath();
            calls.add(exchange.getRequestMethod() + " " + path);
            String body = new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            if (path.endsWith("/result")) {
                resultBodies.add(body);
            }
            byte[] bytes = replies.getOrDefault(path, "{}").getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(statuses.getOrDefault(path, 200), bytes.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(bytes);
            }
        });
        server.start();
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    AiActionService service() {
        AiJwtService jwt = mock(AiJwtService.class);
        when(jwt.issue(any())).thenReturn("internal-token");
        String baseUrl = "http://127.0.0.1:" + server.getAddress().getPort();
        RestClient client = RestClient.create(baseUrl);
        AiActionProperties properties = new AiActionProperties();
        properties.setRoles(Map.of("set_product_tax_category", List.of("ACCOUNTANT", "OWNER")));
        properties.setResultRetryDelaysMs(List.of(0L, 0L));
        return new AiActionService(jwt, new AiResponseMapper(mapper), new AiRestClients(client, client, client, baseUrl),
                mapper, properties, List.of(executor));
    }

    static CustomUserDetails user(String role) {
        return new CustomUserDetails(7L, "kt", "x", List.of(new SimpleGrantedAuthority("ROLE_" + role)), null, true,
                true);
    }

    String status(ResponseEntity<byte[]> response) {
        return mapper.readTree(response.getBody()).get("status").asString();
    }

    @Test
    void confirmClaimsWritesAndReportsApplied() {
        when(executor.change(any(), any(), any())).thenReturn(ActionOutcome.done());
        ResponseEntity<byte[]> response = service().confirm(ID, user("ACCOUNTANT"));
        assertThat(response.getStatusCode().value()).isEqualTo(200);
        assertThat(status(response)).isEqualTo("applied");
        assertThat(calls).containsExactly("GET /ai/actions/" + ID, "POST /ai/actions/" + ID + "/claim",
                "POST /ai/actions/" + ID + "/result");
        assertThat(resultBodies.get(0)).contains("\"outcome\":\"applied\"")
                .contains("66666666-6666-6666-6666-666666666666");
    }

    @Test
    void undoSwapsBeforeAndAfter() {
        replies.put("/ai/actions/" + ID + "/claim", CLAIM.replace("\"op\":\"apply\"", "\"op\":\"undo\""));
        when(executor.change(any(), any(), any())).thenReturn(ActionOutcome.stale("Loại thuế hiện là VAT5"));
        service().undo(ID, user("OWNER"));
        verify(executor).change(mapper.readTree("{\"product_id\":12}"), mapper.readTree("{\"tax_category_id\":4}"),
                mapper.readTree("{\"tax_category_id\":3}"));
        assertThat(resultBodies.get(0)).contains("\"outcome\":\"undo_stale\"").contains("VAT5");
    }

    @Test
    void aRoleWithoutRightIsRefusedBeforeTheClaim() {
        ResponseEntity<byte[]> response = service().confirm(ID, user("WAREHOUSE_STAFF"));
        assertThat(response.getStatusCode().value()).isEqualTo(403);
        assertThat(calls).containsExactly("GET /ai/actions/" + ID);
        verify(executor, never()).change(any(), any(), any());
    }

    @Test
    void aiRefusalsPassThroughAndNothingIsWritten() {
        statuses.put("/ai/actions/" + ID + "/claim", 409);
        replies.put("/ai/actions/" + ID + "/claim", "{\"code\":\"expired\",\"detail\":\"Đề xuất đã hết hạn\"}");
        ResponseEntity<byte[]> response = service().confirm(ID, user("OWNER"));
        assertThat(response.getStatusCode().value()).isEqualTo(409);
        assertThat(mapper.readTree(response.getBody()).get("code").asString()).isEqualTo("expired");
        verify(executor, never()).change(any(), any(), any());
    }

    @Test
    void aFailedReportIsRetriedThenTheErpResultIsStillReturned() {
        when(executor.change(any(), any(), any())).thenReturn(ActionOutcome.done());
        statuses.put("/ai/actions/" + ID + "/result", 503);
        ResponseEntity<byte[]> response = service().confirm(ID, user("OWNER"));
        assertThat(response.getStatusCode().value()).isEqualTo(200);
        assertThat(status(response)).isEqualTo("applied");
        assertThat(mapper.readTree(response.getBody()).get("sync_pending").asBoolean()).isTrue();
        assertThat(resultBodies).hasSize(3);  // 1 + 2 lần thử lại
    }

    @Test
    void anExecutorExceptionIsReportedAsFailed() {
        when(executor.change(any(), any(), any())).thenThrow(new IllegalStateException("db down"));
        service().confirm(ID, user("OWNER"));
        assertThat(resultBodies.get(0)).contains("\"outcome\":\"failed\"");
    }
}
