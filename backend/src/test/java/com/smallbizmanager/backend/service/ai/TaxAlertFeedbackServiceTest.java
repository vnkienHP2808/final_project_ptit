package com.smallbizmanager.backend.service.ai;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.web.client.RestClient;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.sun.net.httpserver.HttpServer;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// POST /api/ai/alerts/{id}/feedback: AI ghi câu trả lời, Java áp loại thuế "apply" vào sản phẩm
class TaxAlertFeedbackServiceTest {

    static final UUID ALERT = UUID.fromString("44444444-4444-4444-4444-444444444444");

    final ObjectMapper mapper = JsonMapper.builder().build();
    final ProductTaxApplier applier = mock(ProductTaxApplier.class);
    final AtomicInteger aiCalls = new AtomicInteger();
    final AtomicReference<String> aiBody = new AtomicReference<>();
    HttpServer server;
    int status = 200;
    String reply = "{}";

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/ai/alerts/" + ALERT + "/feedback", exchange -> {
            aiCalls.incrementAndGet();
            aiBody.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            byte[] bytes = reply.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(status, bytes.length);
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

    TaxAlertFeedbackService service() {
        AiJwtService jwt = mock(AiJwtService.class);
        when(jwt.issue(any())).thenReturn("internal-token");
        String baseUrl = "http://127.0.0.1:" + server.getAddress().getPort();
        RestClient client = RestClient.create(baseUrl);
        return new TaxAlertFeedbackService(jwt, new AiRoutePolicy(), new AiResponseMapper(mapper),
                new AiRestClients(client, client, client, baseUrl), mapper, applier);
    }

    static CustomUserDetails user(String role) {
        return new CustomUserDetails(7L, "kt", "x", List.of(new SimpleGrantedAuthority("ROLE_" + role)), null, true,
                true);
    }

    JsonNode json(ResponseEntity<byte[]> response) {
        return mapper.readTree(response.getBody());
    }

    static byte[] body(String json) {
        return json.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void aConfirmedAlertChangesTheProductsTaxCategory() {
        reply = "{\"alert_id\":\"" + ALERT + "\",\"status\":\"confirmed\",\"apply\":{\"product_id\":9,\"tax_category_id\":26}}";
        when(applier.apply(9L, 26L)).thenReturn(null);
        ResponseEntity<byte[]> response = service().feedback(ALERT, body("{\"action\":\"confirm\"}"), user("ACCOUNTANT"));
        assertThat(response.getStatusCode().value()).isEqualTo(200);
        assertThat(json(response).get("applied").asBoolean()).isTrue();
        assertThat(json(response).get("status").asString()).isEqualTo("confirmed");
        assertThat(aiBody.get()).isEqualTo("{\"action\":\"confirm\"}");
        verify(applier).apply(9L, 26L);
    }

    @Test
    void aDismissedAlertAppliesNothing() {
        reply = "{\"alert_id\":\"" + ALERT + "\",\"status\":\"dismissed\",\"apply\":null}";
        ResponseEntity<byte[]> response = service().feedback(ALERT,
                body("{\"action\":\"dismiss\",\"reason\":\"đúng rồi\"}"), user("OWNER"));
        assertThat(json(response).get("applied").asBoolean()).isFalse();
        verify(applier, never()).apply(anyLong(), anyLong());
    }

    @Test
    void anAlertClosedAtAiButNotAppliedSaysSo() {
        reply = "{\"alert_id\":\"" + ALERT + "\",\"status\":\"confirmed\",\"apply\":{\"product_id\":9,\"tax_category_id\":26}}";
        when(applier.apply(9L, 26L)).thenReturn("Sản phẩm #9 không còn trong hệ thống");
        JsonNode out = json(service().feedback(ALERT, body("{\"action\":\"confirm\"}"), user("ACCOUNTANT")));
        assertThat(out.get("applied").asBoolean()).isFalse();
        assertThat(out.get("apply_error").asString()).contains("#9");
    }

    @Test
    void anUnknownChosenCategoryIsRefusedBeforeAiClosesTheAlert() {
        when(applier.taxCategoryExists(99L)).thenReturn(false);
        ResponseEntity<byte[]> response = service().feedback(ALERT,
                body("{\"action\":\"override\",\"chosen_tax_category_id\":99}"), user("ACCOUNTANT"));
        assertThat(response.getStatusCode().value()).isEqualTo(422);
        assertThat(json(response).get("code").asString()).isEqualTo("unknown_tax_category");
        assertThat(aiCalls.get()).isZero();
    }

    @Test
    void aiErrorsPassThroughAndOtherRolesAreRefused() {
        status = 409;
        reply = "{\"code\":\"conflict\",\"detail\":\"Alert is already confirmed\"}";
        ResponseEntity<byte[]> conflict = service().feedback(ALERT, body("{\"action\":\"confirm\"}"), user("OWNER"));
        assertThat(conflict.getStatusCode().value()).isEqualTo(409);
        assertThat(json(conflict).get("code").asString()).isEqualTo("conflict");

        ResponseEntity<byte[]> cashier = service().feedback(ALERT, body("{\"action\":\"confirm\"}"), user("CASHIER"));
        assertThat(cashier.getStatusCode().value()).isEqualTo(403);
        assertThat(aiCalls.get()).isEqualTo(1);
        verify(applier, never()).apply(anyLong(), anyLong());
    }
}
