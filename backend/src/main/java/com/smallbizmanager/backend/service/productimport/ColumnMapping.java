package com.smallbizmanager.backend.service.productimport;

import java.util.Arrays;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.dto.request.ProductImportColumnChoice;
import com.smallbizmanager.backend.exception.AppException;

// Vị trí các cột trong file. headerIndex là vị trí dòng tiêu đề trong danh sách dòng (-1: chưa biết).
public record ColumnMapping(int headerIndex, Map<ProductImportField, Integer> columns) {

    public static final int HEADER_SCAN_ROWS = 10;
    // số dòng đầu gửi AI khi không cột nào khớp tên (Đợt 2): 10 dòng tìm tiêu đề + 5 dòng mẫu
    public static final int AI_SCAN_ROWS = HEADER_SCAN_ROWS + 5;

    public static final ColumnMapping NONE = new ColumnMapping(-1, Map.of());

    // Dòng tiêu đề nhận theo tên chỉ tin khi khớp từ 2 trường: một ô "Sản phẩm" ở dòng tên bảng không đủ (trước đây khóa
    // sai dòng tiêu đề và ép AI dùng dòng đó)
    public boolean confident() {
        return columns.size() >= 2;
    }

    // .txt có bảng thật: dòng tiêu đề khớp từ 3 trường, hoặc 2 trường trong đó có cột giá. Danh sách gõ tay mở đầu bằng
    // "Sản phẩm, Ghi chú" chỉ khớp tên và mô tả nên để AI đọc như văn bản
    public boolean tableHeader() {
        boolean price = columns.containsKey(ProductImportField.COST_PRICE)
                || columns.containsKey(ProductImportField.SALE_PRICE);
        return columns.size() >= 3 || (columns.size() >= 2 && price);
    }

    // .txt đi đường bảng khi có dòng tiêu đề giống bảng (tableHeader), hoặc là bảng có dấu tách thật: dòng tiêu đề khớp
    // từ 2 trường, có từ 3 cột, và ít nhất 4/5 dòng sau nó có từ 3 cột, không quá số cột tiêu đề ("Tên hàng|ĐVT|Đơn
    // giá"). Bảng như vậy ghép cột được và không bị giới hạn 100 sản phẩm của đường AI đọc văn bản
    public static boolean looksLikeTable(List<List<String>> rows) {
        ColumnMapping found = byName(rows);
        if (found.tableHeader()) {
            return true;
        }
        if (found.columns.size() < 2) {
            return false;
        }
        int width = rows.get(found.headerIndex).size();
        List<List<String>> body = rows.subList(found.headerIndex + 1, rows.size()).stream()
                .filter(row -> row.stream().anyMatch(cell -> cell != null && !cell.isBlank()))
                .toList();
        long shaped = body.stream().filter(row -> row.size() >= 3 && row.size() <= width).count();
        return width >= 3 && !body.isEmpty() && shaped * 5 >= body.size() * 4L;
    }

    // Dòng tiêu đề là dòng khớp nhiều tên cột nhất trong 10 dòng đầu (file thật hay có dòng tên cửa hàng, ngày ở trên).
    // Không khớp tên nào thì headerIndex = -1. Không báo lỗi: Đợt 2 còn nhờ AI ghép phần thiếu.
    public static ColumnMapping byName(List<List<String>> rows) {
        int bestIndex = -1;
        Map<ProductImportField, Integer> best = Map.of();
        for (int i = 0; i < Math.min(HEADER_SCAN_ROWS, rows.size()); i++) {
            Map<ProductImportField, Integer> found = match(rows.get(i));
            if (found.size() > best.size()) {
                best = found;
                bestIndex = i;
            }
        }
        return new ColumnMapping(bestIndex, best);
    }

    // Đợt 1: thiếu cột bắt buộc thì báo đủ tên các cột thiếu
    public static ColumnMapping detect(List<List<String>> rows) {
        return byName(rows).requireComplete();
    }

    public List<String> missing() {
        return Arrays.stream(ProductImportField.values())
                .filter(ProductImportField::required)
                .filter(field -> !columns.containsKey(field))
                .map(ProductImportField::label)
                .toList();
    }

    public ColumnMapping requireComplete() {
        List<String> missing = missing();
        if (!missing.isEmpty()) {
            throw new AppException("MISSING_COLUMNS",
                    "Không tìm thấy cột: " + String.join(", ", missing) + ". Tải file mẫu để xem tên cột",
                    HttpStatus.BAD_REQUEST);
        }
        return this;
    }

    // Cột nhận theo tên giữ nguyên (khớp đúng tên nên tin hơn AI); trường còn thiếu lấy của other nếu cột đó chưa dùng.
    // Dòng tiêu đề nhận theo tên cũng thắng.
    public ColumnMapping fillFrom(ColumnMapping other) {
        Map<ProductImportField, Integer> merged = new EnumMap<>(ProductImportField.class);
        merged.putAll(columns);
        Set<Integer> used = new HashSet<>(columns.values());
        for (ProductImportField field : ProductImportField.values()) {
            Integer column = other.columns().get(field);
            if (column != null && !merged.containsKey(field) && used.add(column)) {
                merged.put(field, column);
            }
        }
        return new ColumnMapping(headerIndex >= 0 ? headerIndex : other.headerIndex(), merged);
    }

    // Cột người dùng chọn ở bảng ghép cột. Sai thì báo, không đoán (FE bình thường không gửi được giá trị sai).
    public static ColumnMapping fromChoice(ProductImportColumnChoice choice, ImportSheet sheet) {
        Integer header = choice.headerIndex();
        // AI được gửi tới AI_SCAN_ROWS dòng đầu khi chưa biết dòng tiêu đề, nên dòng tiêu đề gửi lại có thể nằm dưới 10 dòng
        if (header == null || header < 0 || header >= Math.min(AI_SCAN_ROWS, sheet.lines().size())) {
            throw invalid("Dòng tiêu đề đã chọn không hợp lệ, vui lòng chọn lại file");
        }
        Map<String, Integer> wanted = choice.columns() == null ? Map.of() : choice.columns();
        for (String key : wanted.keySet()) {
            if (ProductImportField.byKey(key) == null) {
                throw invalid("Trường không hợp lệ: " + key);
            }
        }
        Map<ProductImportField, Integer> found = new EnumMap<>(ProductImportField.class);
        Map<Integer, ProductImportField> owner = new HashMap<>();
        for (ProductImportField field : ProductImportField.values()) {
            Integer column = wanted.get(field.name());
            if (column == null) {
                continue;
            }
            if (column < 0 || column >= ProductImportReader.MAX_COLUMNS) {
                throw invalid("Cột đã chọn cho " + field.label() + " không có trong file");
            }
            ProductImportField other = owner.putIfAbsent(column, field);
            if (other != null) {
                throw invalid("Cột %s được chọn cho cả %s và %s".formatted(letter(column), other.label(),
                        field.label()));
            }
            found.put(field, column);
        }
        return new ColumnMapping(header, found);
    }

    // tên cột như Excel: 0 -> A, 26 -> AA
    public static String letter(int column) {
        StringBuilder letters = new StringBuilder();
        for (int n = column + 1; n > 0; n = (n - 1) / 26) {
            letters.insert(0, (char) ('A' + (n - 1) % 26));
        }
        return letters.toString();
    }

    private static AppException invalid(String message) {
        return new AppException("INVALID_COLUMNS", message, HttpStatus.BAD_REQUEST);
    }

    static Map<ProductImportField, Integer> match(List<String> header) {
        Map<ProductImportField, Integer> found = new EnumMap<>(ProductImportField.class);
        for (int c = 0; c < header.size(); c++) {
            String key = ProductImportText.key(header.get(c));
            for (ProductImportField field : ProductImportField.values()) {
                if (!found.containsKey(field) && field.matches(key)) {
                    found.put(field, c);
                    break;
                }
            }
        }
        return found;
    }

    public String get(List<String> cells, ProductImportField field) {
        Integer c = columns.get(field);
        if (c == null || c >= cells.size() || cells.get(c) == null) {
            return "";
        }
        return cells.get(c).trim();
    }
}
