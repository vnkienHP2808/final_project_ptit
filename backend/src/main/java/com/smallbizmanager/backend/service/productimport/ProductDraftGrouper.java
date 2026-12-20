package com.smallbizmanager.backend.service.productimport;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Stream;

import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.dto.request.ProductDraft;
import com.smallbizmanager.backend.dto.response.ProductImportErrorRow;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.util.ImportFileUtil;

// Gộp dòng file thành sản phẩm nháp: các dòng cùng tên (không phân biệt hoa thường, khoảng trắng thừa) là các biến thể
// của một sản phẩm. Lỗi đọc số, hoặc thông tin chung khác nhau giữa các dòng, thì bỏ cả sản phẩm và báo đủ số dòng.
public final class ProductDraftGrouper {

    public static final String DEFAULT_VARIANT_NAME = "Tiêu chuẩn";

    // Bảng sửa (Đợt 3): người dùng đổi tên cho trùng sản phẩm khác để gộp thành biến thể. Gộp các bản nháp cùng tên
    // và cùng đơn vị tính, nhóm hàng, thuế, như dòng cùng tên trong file; ba bản cùng tên mà hai bản giống nhau thì
    // hai bản đó vẫn gộp, bản khác để riêng (checker báo trùng tên). Bản nháp tên trống không gộp. Thứ tự theo lần
    // đầu gặp.
    public static List<ProductDraft> mergeSameName(List<ProductDraft> drafts) {
        return mergeSameName(drafts, draft -> ProductImportText.nameKey(draft.taxName()));
    }

    // taxKey: khóa so thuế. Checker truyền mức thuế đọc được, vì bản hợp lệ đã đổi sang tên chuẩn ("VAT 10%") còn bản
    // lỗi giữ chữ người dùng ghi ("10%")
    public static List<ProductDraft> mergeSameName(List<ProductDraft> drafts, Function<ProductDraft, Object> taxKey) {
        Map<Object, List<ProductDraft>> groups = new LinkedHashMap<>();
        for (ProductDraft draft : drafts) {
            Object key = draft.name() == null || draft.name().isBlank()
                    ? new Object()
                    : List.of(ProductImportText.nameKey(draft.name()), keyOf(draft.unit()), keyOf(draft.categoryName()),
                            taxKey.apply(draft));
            groups.computeIfAbsent(key, k -> new ArrayList<>()).add(draft);
        }
        List<ProductDraft> out = new ArrayList<>();
        for (List<ProductDraft> group : groups.values()) {
            if (group.size() == 1) {
                out.add(group.get(0));
                continue;
            }
            ProductDraft first = group.get(0);
            List<ProductDraft.VariantDraft> variants = group.stream()
                    .flatMap(draft -> draft.variants() == null ? Stream.empty() : draft.variants().stream())
                    .filter(Objects::nonNull)
                    .toList();
            String description = group.stream()
                    .map(ProductDraft::description)
                    .filter(text -> text != null && !text.isBlank())
                    .findFirst()
                    .orElse(null);
            out.add(new ProductDraft(first.name().trim(), description, first.categoryName(), first.unit(),
                    first.taxName(), variants));
        }
        return out;
    }

    private static String keyOf(String value) {
        return ProductImportText.nameKey(value == null ? "" : value);
    }

    public record Result(List<ProductDraft> drafts, List<ProductImportErrorRow> errors) {
    }

    private ProductDraftGrouper() {
    }

    public static Result group(List<RawProductRow> rows) {
        Map<String, List<RawProductRow>> byName = new LinkedHashMap<>();
        List<ProductImportErrorRow> errors = new ArrayList<>();
        for (RawProductRow row : rows) {
            if (row.name().isBlank()) {
                errors.add(new ProductImportErrorRow(List.of(row.rowNumber()), null, "Thiếu tên sản phẩm"));
                continue;
            }
            byName.computeIfAbsent(ProductImportText.nameKey(row.name()), key -> new ArrayList<>()).add(row);
        }
        boolean pointIsDecimal = pointIsDecimal(rows);
        List<ProductDraft> drafts = new ArrayList<>();
        for (List<RawProductRow> group : byName.values()) {
            try {
                drafts.add(toDraft(group, pointIsDecimal));
            } catch (AppException e) {
                errors.add(new ProductImportErrorRow(group.stream().map(RawProductRow::rowNumber).toList(),
                        group.get(0).name().trim(), e.getMessage()));
            }
        }
        return new Result(drafts, errors);
    }

    // File AI đọc (Đợt 3) hay có "hộp 7.000 / thùng 160.000": cùng tên, khác đơn vị tính. Lỗi gộp không có bản nháp nên
    // không sửa được trong bảng; tách thành các sản phẩm riêng, tên kèm đơn vị ("Sữa (hộp)"), người dùng sửa tên được.
    // Dòng trống đơn vị giữ tên (checker báo thiếu đơn vị tính, sửa được). File Excel vẫn báo lỗi gộp như Đợt 1.
    public static List<RawProductRow> splitUnits(List<RawProductRow> rows) {
        Map<String, Set<String>> units = new HashMap<>();
        for (RawProductRow row : rows) {
            if (!row.name().isBlank() && !row.unit().isBlank()) {
                units.computeIfAbsent(ProductImportText.nameKey(row.name()), key -> new HashSet<>())
                        .add(ProductImportText.nameKey(row.unit()));
            }
        }
        return rows.stream().map(row -> {
            if (row.name().isBlank() || row.unit().isBlank()
                    || units.get(ProductImportText.nameKey(row.name())).size() < 2) {
                return row;
            }
            return new RawProductRow(row.rowNumber(), row.name().trim() + " (" + row.unit().trim() + ")",
                    row.variantName(), row.unit(), row.category(), row.tax(), row.sku(), row.barcode(), row.costPrice(),
                    row.salePrice(), row.minimumStock(), row.description(), row.numericFields());
        }).toList();
    }

    // Ô gõ tay (CSV) của các cột số trong cả file: cùng một kiểu viết số (ImportFileUtil.pointIsDecimal)
    private static boolean pointIsDecimal(List<RawProductRow> rows) {
        List<String> texts = new ArrayList<>();
        for (RawProductRow row : rows) {
            for (ProductImportField field : AMOUNT_FIELDS) {
                if (!row.numericFields().contains(field)) {
                    texts.add(amountText(row, field));
                }
            }
        }
        return ImportFileUtil.pointIsDecimal(texts);
    }

    private static final List<ProductImportField> AMOUNT_FIELDS = List.of(
            ProductImportField.COST_PRICE, ProductImportField.SALE_PRICE, ProductImportField.MINIMUM_STOCK);

    private static String amountText(RawProductRow row, ProductImportField field) {
        return switch (field) {
            case COST_PRICE -> row.costPrice();
            case SALE_PRICE -> row.salePrice();
            case MINIMUM_STOCK -> row.minimumStock();
            default -> "";
        };
    }

    private static ProductDraft toDraft(List<RawProductRow> group, boolean pointIsDecimal) {
        requireSame(group, "đơn vị tính", RawProductRow::unit);
        requireSame(group, "nhóm hàng", RawProductRow::category);
        requireSame(group, "thuế GTGT", RawProductRow::tax);
        List<ProductDraft.VariantDraft> variants = new ArrayList<>();
        for (RawProductRow row : group) {
            variants.add(new ProductDraft.VariantDraft(row.rowNumber(),
                    ImportFileUtil.emptyToNull(row.sku()),
                    ImportFileUtil.emptyToNull(row.barcode()),
                    row.variantName().isBlank() ? DEFAULT_VARIANT_NAME : row.variantName().trim(),
                    amount(row, ProductImportField.COST_PRICE, pointIsDecimal),
                    amount(row, ProductImportField.SALE_PRICE, pointIsDecimal),
                    amount(row, ProductImportField.MINIMUM_STOCK, pointIsDecimal)));
        }
        RawProductRow first = group.get(0);
        String description = group.stream()
                .map(RawProductRow::description)
                .filter(text -> !text.isBlank())
                .findFirst()
                .orElse(null);
        return new ProductDraft(first.name().trim(), description, ImportFileUtil.emptyToNull(first.category()),
                first.unit().trim(), first.tax().trim(), variants);
    }

    // ô số thật của Excel đã ở dạng máy ("2.125" là 2,125) nên đọc thẳng; chữ gõ tay mới theo quy tắc số Việt Nam
    private static BigDecimal amount(RawProductRow row, ProductImportField field, boolean pointIsDecimal) {
        String text = amountText(row, field);
        if (row.numericFields().contains(field) && !text.isBlank()) {
            return new BigDecimal(text);
        }
        return ImportFileUtil.parseAmount(text, field.label(), row.rowNumber(), pointIsDecimal);
    }

    private static void requireSame(List<RawProductRow> group, String label, Function<RawProductRow, String> field) {
        Set<String> keys = new LinkedHashSet<>();
        group.forEach(row -> keys.add(ProductImportText.nameKey(field.apply(row))));
        if (keys.size() > 1) {
            List<String> shown = group.stream().map(field).map(String::trim).distinct().toList();
            throw new AppException("IMPORT_CONFLICT",
                    "Cùng tên sản phẩm nhưng khác " + label + ": " + String.join(" / ", shown),
                    HttpStatus.BAD_REQUEST);
        }
    }
}
