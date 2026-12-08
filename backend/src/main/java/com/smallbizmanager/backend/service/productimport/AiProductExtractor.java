package com.smallbizmanager.backend.service.productimport;

import static com.smallbizmanager.backend.service.productimport.ProductImportField.COST_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.MINIMUM_STOCK;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.SALE_PRICE;

import java.net.URI;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientException;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;

import lombok.extern.slf4j.Slf4j;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

// Đợt 3–4 (spec 2026-11-27-product-import §7, §8): gửi file md/docx/PDF, ảnh .jpg/.png (Đợt 4) hoặc .txt không có dòng
// tiêu đề bảng sang AI, nhận các dòng sản phẩm nháp. AI chỉ đọc; Java gộp biến thể và kiểm tra như file Excel, người dùng
// sửa rồi xác nhận. Dùng client upload (chờ 60 s) vì file dài và PDF scan được đọc nhiều lượt. Tên file gốc không gửi đi,
// AI chỉ cần đuôi.
@Slf4j
@Component
public class AiProductExtractor {

    static final String PATH = "/ai/product-import/extract";
    static final int MAX_ROWS = 100;
    // AI trả giá là số máy (4000.0): đọc thẳng như ô số Excel, không theo quy tắc hàng nghìn
    static final Set<ProductImportField> NUMERIC = Set.of(COST_PRICE, SALE_PRICE, MINIMUM_STOCK);
    static final String UNREADABLE = "Không đọc được file, vui lòng kiểm tra lại";
    static final String TOO_MANY = "File có hơn 100 sản phẩm. Danh sách dài vui lòng dùng file Excel mẫu (tối đa 500 dòng)";
    static final String EMPTY = "Không tìm thấy sản phẩm nào trong file";
    // PDF có thể là bản scan: Java không biết file có lớp chữ hay không, nên gợi ý chụp lại cho cả PDF
    static final String EMPTY_PICTURE = EMPTY + ". Nếu là ảnh chụp hoặc bản scan, chụp lại thẳng, đủ sáng, rõ chữ rồi "
            + "thử lại";
    // mã lỗi AI trả (422) -> câu báo người dùng
    static final Map<String, String> MESSAGES = Map.ofEntries(
            Map.entry("scanned_pdf", "PDF này là ảnh scan, không có lớp chữ. Hệ thống chưa đọc được PDF scan, vui lòng "
                    + "dùng file Excel mẫu"),
            Map.entry("too_many_pages", "PDF dài quá 20 trang, vui lòng tách nhỏ hoặc dùng file Excel mẫu"),
            Map.entry("text_too_long", "File dài quá, vui lòng tách nhỏ hoặc dùng file Excel mẫu (tối đa 500 dòng)"),
            Map.entry("too_many_products", TOO_MANY),
            Map.entry("empty_text", "File không có chữ nào để đọc"),
            Map.entry("file_too_large", "File tối đa 10 MB"),
            Map.entry("unreadable_file", UNREADABLE),
            // Đợt 4: ảnh chụp, PDF scan
            Map.entry("too_many_scanned_pages", "PDF scan dài quá 5 trang, vui lòng tách nhỏ hoặc chụp từng trang"),
            // AI giới hạn JPEG 50 megapixel, PNG 25 megapixel: câu báo không ghi số
            Map.entry("image_too_large", "Ảnh lớn quá, vui lòng giảm cỡ ảnh hoặc chụp màn hình ảnh đó rồi tải lên"),
            Map.entry("vision_disabled", "Chưa bật đọc ảnh và PDF scan. Vui lòng dùng file Excel mẫu (bấm Tải file mẫu)"));

    private final boolean enabled;
    private final AiJwtService aiJwtService;
    private final AiRestClients aiRestClients;
    private final ObjectMapper objectMapper;

    public AiProductExtractor(@Value("${ai.product-import.enabled:false}") boolean enabled, AiJwtService aiJwtService,
            AiRestClients aiRestClients, ObjectMapper objectMapper) {
        this.enabled = enabled;
        this.aiJwtService = aiJwtService;
        this.aiRestClients = aiRestClients;
        this.objectMapper = objectMapper;
    }

    public boolean enabled() {
        return enabled;
    }

    public List<RawProductRow> extract(ProductImportFileType type, byte[] content, CustomUserDetails user) {
        if (!enabled) {
            throw new AppException("AI_IMPORT_DISABLED",
                    "Chưa bật đọc file bằng AI. Vui lòng dùng file Excel/CSV (bấm Tải file mẫu)", HttpStatus.BAD_REQUEST);
        }
        String filename = "upload" + suffix(type);
        MultipartBodyBuilder parts = new MultipartBodyBuilder();
        parts.part("file", new ByteArrayResource(content) {
            @Override
            public String getFilename() {
                return filename;
            }
        });
        byte[] body;
        try {
            String token = aiJwtService.issue(user);
            body = aiRestClients.uploadClient().post()
                    .uri(URI.create(aiRestClients.baseUrl() + PATH))
                    .headers(headers -> headers.set(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                    .contentType(MediaType.MULTIPART_FORM_DATA)
                    .body(parts.build())
                    .retrieve()
                    .body(byte[].class);
        } catch (HttpClientErrorException e) {
            throw rejected(e);
        } catch (RestClientException | IllegalStateException e) {
            log.warn("Không đọc file bằng AI được: {}", e.getMessage());
            throw unavailable();
        }
        if (body == null || body.length == 0) {
            throw unavailable();
        }
        try {
            return rows(objectMapper.readTree(body), type);
        } catch (JacksonException e) {
            log.warn("AI đọc file trả JSON hỏng: {}", e.getMessage());
            throw unavailable();
        }
    }

    private static String suffix(ProductImportFileType type) {
        return switch (type) {
            case MARKDOWN -> ".md";
            case DOCX -> ".docx";
            case PDF -> ".pdf";
            case JPEG -> ".jpg";
            case PNG -> ".png";
            default -> ".txt";
        };
    }

    // 4xx có mã lỗi của AI (file scan, quá dài...) thì báo người dùng; 401/403 là lỗi cấu hình JWT, không phải lỗi file
    private AppException rejected(HttpClientErrorException e) {
        int status = e.getStatusCode().value();
        String code = null;
        try {
            JsonNode node = objectMapper.readTree(e.getResponseBodyAsByteArray()).path("code");
            code = node.isString() ? node.asString() : null;
        } catch (JacksonException ignored) {
            // thân lỗi không phải JSON: báo chung
        }
        if (status == 401 || status == 403) {
            log.warn("AI từ chối JWT khi đọc file: {}", status);
            return unavailable();
        }
        return new AppException("IMPORT_FILE_REJECTED", MESSAGES.getOrDefault(code, UNREADABLE),
                HttpStatus.BAD_REQUEST);
    }

    private static AppException unavailable() {
        return new AppException("AI_UNAVAILABLE",
                "Chưa đọc được file bằng AI, vui lòng thử lại sau hoặc dùng file Excel mẫu",
                HttpStatus.SERVICE_UNAVAILABLE);
    }

    private List<RawProductRow> rows(JsonNode reply, ProductImportFileType type) {
        JsonNode items = reply.path("rows");
        if (!items.isArray()) {
            log.warn("AI đọc file trả kết quả không có rows");
            throw unavailable();
        }
        if (items.isEmpty()) {
            boolean picture = type == ProductImportFileType.JPEG || type == ProductImportFileType.PNG
                    || type == ProductImportFileType.PDF;
            throw new AppException("EMPTY_FILE", picture ? EMPTY_PICTURE : EMPTY, HttpStatus.BAD_REQUEST);
        }
        if (items.size() > MAX_ROWS) {
            throw new AppException("TOO_MANY_ROWS", TOO_MANY, HttpStatus.BAD_REQUEST);
        }
        List<RawProductRow> rows = new ArrayList<>(items.size());
        for (int i = 0; i < items.size(); i++) {
            JsonNode item = items.get(i);
            // AI đánh số theo thứ tự sản phẩm trích được (spec §4)
            rows.add(new RawProductRow(i + 1, text(item, "name"), text(item, "variant_name"), text(item, "unit"),
                    text(item, "category"), text(item, "tax"), text(item, "sku"), text(item, "barcode"),
                    amount(item, "cost_price"), amount(item, "sale_price"), amount(item, "minimum_stock"),
                    text(item, "description"), NUMERIC));
        }
        return rows;
    }

    private static String text(JsonNode item, String field) {
        JsonNode value = item.path(field);
        return value.isString() ? Normalizer.normalize(value.asString().trim(), Normalizer.Form.NFC) : "";
    }

    private static String amount(JsonNode item, String field) {
        JsonNode value = item.path(field);
        return value.isNumber() ? value.decimalValue().stripTrailingZeros().toPlainString() : "";
    }
}
