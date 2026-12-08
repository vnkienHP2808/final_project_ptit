package com.smallbizmanager.backend.service.productimport;

import java.net.URI;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Stream;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClientException;

import com.smallbizmanager.backend.config.AiHttpConfig.AiRestClients;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.ai.AiJwtService;
import com.smallbizmanager.backend.util.ImportFileUtil;

import lombok.extern.slf4j.Slf4j;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;
import tools.jackson.databind.node.ObjectNode;

// Đợt 2 (spec 2026-11-27-product-import §6): nhận cột theo tên thiếu cột bắt buộc thì nhờ AI ghép cột. Chỉ gửi dòng
// tiêu đề và 5 dòng mẫu (chưa biết dòng tiêu đề thì 15 dòng đầu), mỗi ô cắt còn 100 ký tự. AI chỉ trả chỉ số cột; Java
// kiểm lại rồi đọc cả file bằng code như Đợt 1. Lỗi gì cũng trả rỗng để người dùng nhận câu báo thiếu cột, không phải 500.
@Slf4j
@Component
public class AiColumnMapper {

    static final String PATH = "/ai/product-import/map-columns";
    static final int SAMPLE_ROWS = 5;
    static final int MAX_CELL_CHARS = 100;

    private final boolean enabled;
    private final AiJwtService aiJwtService;
    private final AiRestClients aiRestClients;
    private final ObjectMapper objectMapper;

    public AiColumnMapper(@Value("${ai.product-import.enabled:false}") boolean enabled, AiJwtService aiJwtService,
            AiRestClients aiRestClients, ObjectMapper objectMapper) {
        this.enabled = enabled;
        this.aiJwtService = aiJwtService;
        this.aiRestClients = aiRestClients;
        this.objectMapper = objectMapper;
    }

    public boolean enabled() {
        return enabled;
    }

    // knownHeaderIndex: dòng tiêu đề nhận theo tên (-1: chưa biết)
    public Optional<ColumnMapping> map(ImportSheet sheet, int knownHeaderIndex, CustomUserDetails user) {
        if (!enabled) {
            return Optional.empty();
        }
        boolean known = knownHeaderIndex >= 0;
        int from = known ? knownHeaderIndex : 0;
        int to = known ? knownHeaderIndex + 1 + SAMPLE_ROWS : ColumnMapping.AI_SCAN_ROWS;
        List<List<String>> rows = sheet.cells(from, to).stream().map(AiColumnMapper::trimmed).toList();
        if (rows.isEmpty()) {
            return Optional.empty();
        }
        ObjectNode body = objectMapper.createObjectNode();
        body.set("rows", objectMapper.valueToTree(rows));
        if (known) {
            body.put("header_row", 0);
        } else {
            body.putNull("header_row");
        }
        try {
            String token = aiJwtService.issue(user);
            byte[] reply = aiRestClients.defaultClient().post()
                    .uri(URI.create(aiRestClients.baseUrl() + PATH))
                    .headers(headers -> headers.set(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(objectMapper.writeValueAsBytes(body))
                    .retrieve()
                    .body(byte[].class);
            if (reply == null) {
                return Optional.empty();
            }
            Optional<ColumnMapping> mapping = parse(objectMapper.readTree(reply), from, rows, known);
            if (mapping.isEmpty()) {
                log.warn("AI ghép cột trả dòng tiêu đề không hợp lệ");
            }
            return mapping;
        } catch (RestClientException | IllegalStateException | JacksonException e) {
            log.warn("Không ghép cột bằng AI được: {}", e.getMessage());
            return Optional.empty();
        }
    }

    // Không tin AI: dòng tiêu đề phải nằm trong các dòng đã gửi (Java đã biết thì giữ dòng của Java), cột phải nằm trong
    // các dòng đã gửi, chỉ số phải là số nguyên, hai trường cùng một cột thì bỏ cả hai để người dùng chọn.
    private static Optional<ColumnMapping> parse(JsonNode reply, int from, List<List<String>> rows, boolean known) {
        JsonNode header = reply.get("header_row");
        JsonNode columns = reply.get("columns");
        if (header == null || !header.isInt() || columns == null || !columns.isObject()) {
            return Optional.empty();
        }
        int relative = known ? 0 : header.asInt();
        if (relative < 0 || relative >= rows.size()) {
            return Optional.empty();
        }
        int width = rows.stream().mapToInt(List::size).max().orElse(0);
        Map<ProductImportField, Integer> found = new EnumMap<>(ProductImportField.class);
        Map<Integer, Integer> uses = new HashMap<>();
        for (ProductImportField field : ProductImportField.values()) {
            JsonNode column = columns.get(field.name());
            if (column != null && column.isInt() && column.asInt() >= 0 && column.asInt() < width) {
                found.put(field, column.asInt());
                uses.merge(column.asInt(), 1, Integer::sum);
            }
        }
        found.values().removeIf(column -> uses.get(column) > 1);
        if (!known && !looksLikeHeader(rows.get(relative), found)) {
            return Optional.empty();
        }
        return Optional.of(new ColumnMapping(from + relative, found));
    }

    // Dòng tiêu đề AI chọn phải có từ 2 ô có chữ (không phải dòng trống hay dòng tên bảng) và không phải dòng sản phẩm
    // đầu tiên (nhận dòng đó làm tiêu đề thì mất sản phẩm mà không báo): dòng sản phẩm có mọi ô giá không trống là số
    // tiền. Tiêu đề cột giá là năm ("2024") hay "-" vẫn nhận khi ô giá kia có chữ, hoặc dòng có ô đúng tên cột
    private static boolean looksLikeHeader(List<String> cells, Map<ProductImportField, Integer> found) {
        if (cells.stream().filter(cell -> cell != null && !cell.isBlank()).count() < 2) {
            return false;
        }
        if (!ColumnMapping.match(cells).isEmpty()) {
            return true;
        }
        List<String> prices = Stream.of(ProductImportField.COST_PRICE, ProductImportField.SALE_PRICE)
                .map(found::get)
                .filter(column -> column != null && column < cells.size())
                .map(cells::get)
                .filter(cell -> cell != null && !cell.isBlank())
                .toList();
        return prices.isEmpty() || !prices.stream().allMatch(AiColumnMapper::isAmount);
    }

    private static boolean isAmount(String text) {
        try {
            return ImportFileUtil.parseAmount(text, "", 0) != null;
        } catch (AppException e) {
            return false;
        }
    }

    // bỏ ô trống cuối dòng, cắt ô dài còn 100 ký tự
    static List<String> trimmed(List<String> cells) {
        int end = cells.size();
        while (end > 0 && (cells.get(end - 1) == null || cells.get(end - 1).isBlank())) {
            end--;
        }
        return cells.subList(0, end).stream()
                .map(cell -> cell == null ? "" : cell)
                .map(cell -> cell.length() > MAX_CELL_CHARS ? cell.substring(0, MAX_CELL_CHARS) : cell)
                .toList();
    }
}
