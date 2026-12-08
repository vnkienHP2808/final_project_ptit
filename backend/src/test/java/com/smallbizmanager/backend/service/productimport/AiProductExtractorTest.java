package com.smallbizmanager.backend.service.productimport;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.web.client.RestClient;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;
import com.sun.net.httpserver.HttpServer;

import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.json.JsonMapper;

// Đợt 3 (spec 2026-11-27-product-import §7): gửi file multipart bằng JWT người dùng, đọc dòng AI trả, lỗi nào cũng ra câu
// báo tiếng Việt (không 500)
class AiProductExtractorTest {

    final ObjectMapper json = JsonMapper.builder().build();
    final AtomicInteger calls = new AtomicInteger();
    final AtomicReference<String> sent = new AtomicReference<>();
    final AtomicReference<String> auth = new AtomicReference<>();
    final AtomicReference<String> contentType = new AtomicReference<>();
    HttpServer server;
    int status = 200;
    String reply = "{\"rows\": []}";

    static final CustomUserDetails USER = new CustomUserDetails(7L, "kho", "x",
            List.of(new SimpleGrantedAuthority("ROLE_WAREHOUSE_STAFF")), null, true, true);
    static final byte[] PDF_BYTES = "%PDF-1.4 bang gia".getBytes(StandardCharsets.UTF_8);

    @BeforeEach
    void start() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext(AiProductExtractor.PATH, exchange -> {
            calls.incrementAndGet();
            sent.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            auth.set(exchange.getRequestHeaders().getFirst("Authorization"));
            contentType.set(exchange.getRequestHeaders().getFirst("Content-Type"));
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

    AiProductExtractor extractor(boolean enabled, String baseUrl) {
        AiJwtService jwt = mock(AiJwtService.class);
        when(jwt.issue(any())).thenReturn("internal-token");
        RestClient client = RestClient.create(baseUrl);
        return new AiProductExtractor(enabled, jwt, new AiRestClients(client, client, client, baseUrl), json);
    }

    AiProductExtractor extractor() {
        return extractor(true, "http://127.0.0.1:" + server.getAddress().getPort());
    }

    private AppException failure(AiProductExtractor extractor) {
        return assertThrows(AppException.class, () -> extractor.extract(ProductImportFileType.PDF, PDF_BYTES, USER));
    }

    @Test
    void extract_guiMultipartBangJwt_docDongNhuOSoExcel() {
        reply = """
                {"rows": [
                  {"name": " Nước suối ", "variant_name": "500ml", "unit": "chai", "category": null, "tax": "8%",
                   "sku": null, "barcode": null, "cost_price": 4000.0, "sale_price": 6000, "minimum_stock": null,
                   "description": null},
                  {"name": "Bánh quy", "variant_name": null, "unit": "hộp", "category": null, "tax": null,
                   "sku": null, "barcode": "0893", "cost_price": null, "sale_price": 28500.5, "minimum_stock": 2,
                   "description": "giòn"}
                ]}""";

        List<RawProductRow> rows = extractor().extract(ProductImportFileType.PDF, PDF_BYTES, USER);

        assertThat(calls.get()).isEqualTo(1);
        assertThat(auth.get()).isEqualTo("Bearer internal-token");
        assertThat(contentType.get()).startsWith("multipart/form-data");
        // tên file gốc không gửi đi: AI chỉ cần đuôi
        assertThat(sent.get()).contains("name=\"file\"").contains("filename=\"upload.pdf\"")
                .contains("%PDF-1.4 bang gia");
        assertThat(rows).containsExactly(
                new RawProductRow(1, "Nước suối", "500ml", "chai", "", "8%", "", "", "4000", "6000", "", "",
                        AiProductExtractor.NUMERIC),
                new RawProductRow(2, "Bánh quy", "", "hộp", "", "", "", "0893", "", "28500.5", "2", "giòn",
                        AiProductExtractor.NUMERIC));
    }

    @Test
    void extract_aiTuChoiFile_baoCauTiengViet() {
        status = 422;
        reply = "{\"code\": \"scanned_pdf\", \"detail\": \"The PDF has no text layer\"}";
        AppException scanned = failure(extractor());
        assertThat(scanned.getCode()).isEqualTo("IMPORT_FILE_REJECTED");
        assertThat(scanned.getStatus()).isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(scanned.getMessage()).startsWith("PDF này là ảnh scan");

        reply = "{\"code\": \"something_new\"}";
        assertThat(failure(extractor()).getMessage()).isEqualTo("Không đọc được file, vui lòng kiểm tra lại");
    }

    @Test
    void extract_aiLoiTraLoiHongHoacRong_baoRo() {
        status = 503;
        reply = "{\"code\": \"llm_unavailable\"}";
        AppException down = failure(extractor());
        assertThat(down.getCode()).isEqualTo("AI_UNAVAILABLE");
        assertThat(down.getStatus()).isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);

        status = 401;
        reply = "{\"code\": \"invalid_token\"}";
        assertThat(failure(extractor()).getCode()).isEqualTo("AI_UNAVAILABLE");

        status = 200;
        reply = "not json";
        assertThat(failure(extractor()).getCode()).isEqualTo("AI_UNAVAILABLE");

        reply = "{\"rows\": []}";
        AppException empty = failure(extractor());
        assertThat(empty.getCode()).isEqualTo("EMPTY_FILE");
        assertThat(empty.getMessage()).isEqualTo(AiProductExtractor.EMPTY_PICTURE);
    }

    @Test
    void extract_quaNhieuDong_goiYDungMauExcel() {
        StringBuilder many = new StringBuilder("{\"rows\": [");
        for (int i = 0; i <= AiProductExtractor.MAX_ROWS; i++) {
            many.append(i == 0 ? "" : ",").append("{\"name\": \"Hàng ").append(i).append("\"}");
        }
        reply = many.append("]}").toString();
        AppException tooMany = failure(extractor());
        assertThat(tooMany.getCode()).isEqualTo("TOO_MANY_ROWS");
        assertThat(tooMany.getMessage()).contains("Excel mẫu");
    }

    @Test
    void extract_chuaBatHoacKhongKetNoiDuoc() throws IOException {
        AppException off = failure(extractor(false, "http://127.0.0.1:" + server.getAddress().getPort()));
        assertThat(off.getCode()).isEqualTo("AI_IMPORT_DISABLED");
        assertThat(calls.get()).isZero();

        int closed;
        try (ServerSocket socket = new ServerSocket(0)) {
            closed = socket.getLocalPort();
        }
        assertThat(failure(extractor(true, "http://127.0.0.1:" + closed)).getCode()).isEqualTo("AI_UNAVAILABLE");
    }

    @Test
    void extract_anhGuiDuoiJpg_rongThiGoiYChupLai() {
        byte[] jpg = { (byte) 0xFF, (byte) 0xD8, (byte) 0xFF, 1, 2 };
        AppException empty = assertThrows(AppException.class,
                () -> extractor().extract(ProductImportFileType.JPEG, jpg, USER));

        assertThat(sent.get()).contains("filename=\"upload.jpg\"");
        assertThat(empty.getCode()).isEqualTo("EMPTY_FILE");
        assertThat(empty.getMessage()).isEqualTo("Không tìm thấy sản phẩm nào trong file. Nếu là ảnh chụp hoặc bản "
                + "scan, chụp lại thẳng, đủ sáng, rõ chữ rồi thử lại");

        reply = "{\"rows\": []}";
        AppException doc = assertThrows(AppException.class,
                () -> extractor().extract(ProductImportFileType.DOCX, new byte[] { 'P', 'K', 3, 4 }, USER));
        assertThat(doc.getMessage()).isEqualTo("Không tìm thấy sản phẩm nào trong file");
    }

    @Test
    void extract_aiTuChoiAnhVaPdfScan_baoCauTiengViet() {
        status = 422;
        reply = "{\"code\": \"too_many_scanned_pages\"}";
        assertThat(failure(extractor()).getMessage())
                .isEqualTo("PDF scan dài quá 5 trang, vui lòng tách nhỏ hoặc chụp từng trang");
        reply = "{\"code\": \"image_too_large\"}";
        assertThat(failure(extractor()).getMessage())
                .isEqualTo("Ảnh lớn quá, vui lòng giảm cỡ ảnh hoặc chụp màn hình ảnh đó rồi tải lên");
        reply = "{\"code\": \"vision_disabled\"}";
        assertThat(failure(extractor()).getMessage())
                .isEqualTo("Chưa bật đọc ảnh và PDF scan. Vui lòng dùng file Excel mẫu (bấm Tải file mẫu)");
    }
}
