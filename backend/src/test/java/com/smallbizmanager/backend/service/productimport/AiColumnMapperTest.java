package com.smallbizmanager.backend.service.productimport;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.web.client.RestClient;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;
import com.sun.net.httpserver.HttpServer;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// Đợt 2 (spec 2026-11-27-product-import §6): Java gửi ít dòng, không tin chỉ số AI trả, lỗi gì cũng trả rỗng
class AiColumnMapperTest {

    final ObjectMapper json = JsonMapper.builder().build();
    final AtomicInteger calls = new AtomicInteger();
    final AtomicReference<String> sent = new AtomicReference<>();
    final AtomicReference<String> auth = new AtomicReference<>();
    HttpServer server;
    int status = 200;
    String reply = "{}";

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext(AiColumnMapper.PATH, exchange -> {
            calls.incrementAndGet();
            sent.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            auth.set(exchange.getRequestHeaders().getFirst("Authorization"));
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

    AiColumnMapper mapper(boolean enabled, String baseUrl) {
        AiJwtService jwt = mock(AiJwtService.class);
        when(jwt.issue(any())).thenReturn("internal-token");
        RestClient client = RestClient.create(baseUrl);
        return new AiColumnMapper(enabled, jwt, new AiRestClients(client, client, client, baseUrl), json);
    }

    AiColumnMapper mapper() {
        return mapper(true, "http://127.0.0.1:" + server.getAddress().getPort());
    }

    static final CustomUserDetails USER = new CustomUserDetails(7L, "kho", "x",
            List.of(new SimpleGrantedAuthority("ROLE_WAREHOUSE_STAFF")), null, true, true);

    @SafeVarargs
    static ImportSheet sheet(List<String>... rows) {
        List<ImportSheet.Line> lines = new ArrayList<>();
        for (int i = 0; i < rows.length; i++) {
            lines.add(new ImportSheet.Line(i + 1, rows[i], Set.of()));
        }
        return new ImportSheet(lines, true);
    }

    static ImportSheet longSheet(int count) {
        List<ImportSheet.Line> lines = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            lines.add(new ImportSheet.Line(i + 1, List.of("Hàng " + i, "chai", "8", "1000", "2000"), Set.of()));
        }
        return new ImportSheet(lines, true);
    }

    JsonNode body() {
        return json.readTree(sent.get());
    }

    @Test
    void map_chuaBietDongTieuDe_gui15DongDau_catO100KyTu() {
        // không ghép cột giá: longSheet toàn dòng dữ liệu, dòng có số tiền ở cột giá không được nhận làm tiêu đề
        reply = "{\"header_row\": 1, \"columns\": {\"NAME\": 0, \"UNIT\": 1}}";
        ImportSheet sheet = longSheet(30);

        Optional<ColumnMapping> result = mapper().map(sheet, -1, USER);

        assertThat(body().get("rows").size()).isEqualTo(15);
        assertThat(body().get("header_row").isNull()).isTrue();
        assertThat(auth.get()).isEqualTo("Bearer internal-token");
        assertThat(result).contains(new ColumnMapping(1, Map.of(ProductImportField.NAME, 0,
                ProductImportField.UNIT, 1)));
    }

    @Test
    void map_daBietDongTieuDe_guiTieuDeVa5DongMau_giuDongCuaJava() {
        reply = "{\"header_row\": 4, \"columns\": {\"NAME\": 0}}";
        ImportSheet sheet = longSheet(30);

        Optional<ColumnMapping> result = mapper().map(sheet, 2, USER);

        assertThat(body().get("rows").size()).isEqualTo(6);
        assertThat(body().get("rows").get(0).get(0).asString()).isEqualTo("Hàng 2");
        assertThat(body().get("header_row").asInt()).isEqualTo(0);
        assertThat(result.orElseThrow().headerIndex()).isEqualTo(2);
    }

    @Test
    void trimmed_boOTrongCuoiDong_catOQuaDai() {
        assertThat(AiColumnMapper.trimmed(List.of("a", "x".repeat(150), "", " ")))
                .containsExactly("a", "x".repeat(100));
    }

    @Test
    void parse_haiTruongCungMotCot_boCaHai() {
        reply = "{\"header_row\": 0, \"columns\": {\"NAME\": 0, \"COST_PRICE\": 3, \"SALE_PRICE\": 3}}";

        Optional<ColumnMapping> result = mapper().map(sheet(List.of("Tên", "ĐV", "Thuế", "Giá")), -1, USER);

        assertThat(result.orElseThrow().columns()).isEqualTo(Map.of(ProductImportField.NAME, 0));
    }

    @Test
    void parse_cotNgoaiBangTruongLaSoThapPhan_boQua() {
        reply = "{\"header_row\": 0, \"columns\": {\"NAME\": 0, \"UNIT\": 9, \"PRICE\": 1, \"TAX\": 1.5}}";

        Optional<ColumnMapping> result = mapper().map(sheet(List.of("Tên", "ĐV", "Thuế")), -1, USER);

        assertThat(result.orElseThrow().columns()).isEqualTo(Map.of(ProductImportField.NAME, 0));
    }

    @Test
    void parse_dongTieuDeNgoaiCacDongDaGui_traRong() {
        reply = "{\"header_row\": 7, \"columns\": {\"NAME\": 0}}";

        assertThat(mapper().map(sheet(List.of("Tên"), List.of("Nước")), -1, USER)).isEmpty();
    }

    @Test
    void parse_aiChonDongTrongHoacDongTenBang_traRong() {
        reply = "{\"header_row\": 1, \"columns\": {\"NAME\": 0, \"SALE_PRICE\": 1}}";

        ImportSheet blank = sheet(List.of("CỬA HÀNG MINH AN"), List.of("", ""), List.of("Nước", "6.000"));
        assertThat(mapper().map(blank, -1, USER)).isEmpty();

        reply = "{\"header_row\": 0, \"columns\": {\"NAME\": 0, \"SALE_PRICE\": 1}}";
        assertThat(mapper().map(blank, -1, USER)).isEmpty();
    }

    @Test
    void parse_aiChonDongSanPhamLamTieuDe_traRong() {
        reply = "{\"header_row\": 1, \"columns\": {\"NAME\": 0, \"COST_PRICE\": 1, \"SALE_PRICE\": 2}}";

        ImportSheet sheet = sheet(List.of("Tên", "Vào", "Ra"), List.of("Nước suối", "4.000", "6.000đ"),
                List.of("Bánh quy", "20.000", "28.000"));

        assertThat(mapper().map(sheet, -1, USER)).isEmpty();
    }

    @Test
    void parse_tieuDeCotGiaLaSoHoacGach_vanNhan() {
        // tiêu đề cột giá bán là năm ("2024"): còn cột giá nhập có chữ nên không phải dòng sản phẩm
        reply = "{\"header_row\": 0, \"columns\": {\"NAME\": 0, \"COST_PRICE\": 1, \"SALE_PRICE\": 2}}";
        ImportSheet year = sheet(List.of("Hàng", "Vào", "2024"), List.of("Nước suối", "4.000", "6.000"));
        assertThat(mapper().map(year, -1, USER).orElseThrow().headerIndex()).isEqualTo(0);

        // cả hai cột giá là số nhưng dòng có ô đúng tên cột ("Tên hàng"): dòng tiêu đề
        ImportSheet named = sheet(List.of("Tên hàng", "2023", "-"), List.of("Nước suối", "4.000", "6.000"));
        assertThat(mapper().map(named, -1, USER).orElseThrow().headerIndex()).isEqualTo(0);

        // dòng sản phẩm thiếu giá nhập: ô giá còn lại là số nên vẫn không nhận làm tiêu đề
        reply = "{\"header_row\": 1, \"columns\": {\"NAME\": 0, \"COST_PRICE\": 1, \"SALE_PRICE\": 2}}";
        ImportSheet missing = sheet(List.of("Hàng", "Vào", "Ra"), List.of("Nước suối", "", "6.000"));
        assertThat(mapper().map(missing, -1, USER)).isEmpty();
    }

    @Test
    void parse_dongTieuDeHopLe_vanNhan() {
        reply = "{\"header_row\": 0, \"columns\": {\"NAME\": 0, \"COST_PRICE\": 1, \"SALE_PRICE\": 2}}";

        ImportSheet sheet = sheet(List.of("Tên", "Vào", "Ra"), List.of("Nước suối", "4.000", "6.000đ"));

        assertThat(mapper().map(sheet, -1, USER).orElseThrow().headerIndex()).isEqualTo(0);
    }

    @Test
    void map_aiTraLoi503_traRong() {
        status = 503;
        reply = "{\"code\": \"llm_unavailable\", \"detail\": \"x\"}";

        assertThat(mapper().map(sheet(List.of("Tên")), -1, USER)).isEmpty();
    }

    @Test
    void map_khongKetNoiDuoc_traRong() throws IOException {
        int port;
        try (ServerSocket socket = new ServerSocket(0)) {
            port = socket.getLocalPort();  // cổng vừa đóng: không ai nghe
        }

        assertThat(mapper(true, "http://127.0.0.1:" + port).map(sheet(List.of("Tên")), -1, USER)).isEmpty();
    }

    @Test
    void map_coTat_hoacFileRong_khongGoiAi() {
        assertThat(mapper(false, "http://127.0.0.1:" + server.getAddress().getPort())
                .map(sheet(List.of("Tên")), -1, USER)).isEmpty();
        assertThat(mapper().map(new ImportSheet(List.of(), true), -1, USER)).isEmpty();
        assertThat(calls.get()).isZero();
    }
}
