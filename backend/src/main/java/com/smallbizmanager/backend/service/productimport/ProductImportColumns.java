package com.smallbizmanager.backend.service.productimport;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import com.smallbizmanager.backend.dto.request.ProductImportColumnChoice;
import com.smallbizmanager.backend.dto.response.ProductImportColumnsView;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.security.CustomUserDetails;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.ObjectMapper;

// Chọn cột cho một lần xem trước (spec 2026-11-27-product-import §5.1, §6): cột người dùng đã chọn > nhận theo tên >
// AI ghép phần còn thiếu. Người dùng đã chọn thì không gọi AI nữa (tốn tiền, và AI có thể trả khác lần trước).
@Component
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ProductImportColumns {

    public enum Source { HEADER, AI, USER }

    public record Resolved(ColumnMapping mapping, Source source) {
    }

    AiColumnMapper aiColumnMapper;
    ObjectMapper objectMapper;

    // chosenJson: phần "columns" FE gửi kèm khi xem trước lại (null: lần đầu)
    public Resolved resolve(ImportSheet sheet, String chosenJson, CustomUserDetails user) {
        if (chosenJson != null && !chosenJson.isBlank()) {
            return new Resolved(ColumnMapping.fromChoice(parse(chosenJson), sheet), Source.USER);
        }
        ColumnMapping byName = ColumnMapping.byName(sheet.cells(0, ColumnMapping.HEADER_SCAN_ROWS));
        if (byName.missing().isEmpty()) {
            return new Resolved(byName, Source.HEADER);
        }
        if (!aiColumnMapper.enabled()) {
            byName.requireComplete();  // ném lỗi thiếu cột như Đợt 1
        }
        // dòng khớp yếu không ép AI dùng làm dòng tiêu đề; AI chọn đúng dòng đó thì vẫn giữ các cột đã khớp tên
        int known = byName.confident() ? byName.headerIndex() : -1;
        Optional<ColumnMapping> ai = aiColumnMapper.map(sheet, known, user);
        if (ai.isEmpty()) {
            throw new AppException("MISSING_COLUMNS", ("Không tìm thấy cột: %s. Chưa ghép cột tự động được, "
                    + "vui lòng đặt tên cột theo file mẫu").formatted(String.join(", ", byName.missing())),
                    HttpStatus.BAD_REQUEST);
        }
        ColumnMapping base = byName.confident() || ai.get().headerIndex() == byName.headerIndex()
                ? byName : ColumnMapping.NONE;
        return new Resolved(base.fillFrom(ai.get()), Source.AI);
    }

    private ProductImportColumnChoice parse(String json) {
        ProductImportColumnChoice choice;
        try {
            choice = objectMapper.readValue(json, ProductImportColumnChoice.class);
        } catch (JacksonException e) {
            choice = null;
        }
        // "null" là JSON hợp lệ nhưng không phải cột đã chọn
        if (choice == null) {
            throw new AppException("INVALID_COLUMNS", "Cột đã chọn không đọc được, vui lòng chọn lại",
                    HttpStatus.BAD_REQUEST);
        }
        return choice;
    }

    // Bảng ghép cột cho FE; null khi nhận đủ cột theo tên (giao diện như Đợt 1). headers đủ rộng để chọn được cả cột có
    // dữ liệu mà ô tiêu đề trống.
    public static ProductImportColumnsView view(ImportSheet sheet, Resolved resolved) {
        if (resolved.source() == Source.HEADER) {
            return null;
        }
        ColumnMapping mapping = resolved.mapping();
        int header = mapping.headerIndex();
        int width = sheet.cells(header, header + 1 + AiColumnMapper.SAMPLE_ROWS).stream()
                .mapToInt(cells -> AiColumnMapper.trimmed(cells).size())
                .max()
                .orElse(0);
        width = Math.min(Math.max(width, mapping.columns().values().stream().mapToInt(c -> c + 1).max().orElse(0)),
                ProductImportReader.MAX_COLUMNS);
        List<String> titles = AiColumnMapper.trimmed(sheet.lines().get(header).cells());
        List<String> headers = new ArrayList<>(width);
        for (int c = 0; c < width; c++) {
            headers.add(c < titles.size() ? titles.get(c) : "");
        }
        Map<String, Integer> columns = new LinkedHashMap<>();
        mapping.columns().forEach((field, column) -> columns.put(field.name(), column));
        List<ProductImportColumnsView.FieldView> fields = Arrays.stream(ProductImportField.values())
                .map(field -> new ProductImportColumnsView.FieldView(field.name(), field.label(), field.required()))
                .toList();
        return new ProductImportColumnsView(resolved.source().name(), header, sheet.lines().get(header).number(),
                headers, columns, mapping.missing(), fields);
    }
}
