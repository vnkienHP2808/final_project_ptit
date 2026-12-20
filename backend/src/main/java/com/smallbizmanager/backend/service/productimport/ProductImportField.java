package com.smallbizmanager.backend.service.productimport;

import java.util.Set;

// Các cột đọc được khi nhập sản phẩm; thứ tự enum là thứ tự cột của file mẫu. Tên khác viết ở dạng ProductImportText.key.
public enum ProductImportField {
    NAME("Tên sản phẩm", true, "ten san pham", "ten hang", "ten hang hoa", "ten mat hang", "mat hang", "san pham"),
    VARIANT_NAME("Tên biến thể", false, "ten bien the", "bien the", "quy cach", "phan loai"),
    UNIT("Đơn vị tính", true, "don vi tinh", "dvt", "don vi"),
    CATEGORY("Nhóm hàng", false, "nhom hang", "nhom san pham", "danh muc", "loai hang"),
    TAX("Thuế GTGT", true, "thue gtgt", "thue suat", "thue suat gtgt", "vat", "muc thue", "thue"),
    SKU("SKU", false, "sku", "ma hang", "ma san pham", "ma sp"),
    BARCODE("Mã vạch", false, "ma vach", "barcode", "ean"),
    COST_PRICE("Giá nhập", true, "gia nhap", "gia von", "don gia nhap", "gia mua"),
    SALE_PRICE("Giá bán", true, "gia ban", "gia ban le", "don gia ban", "gia le"),
    MINIMUM_STOCK("Tồn tối thiểu", false, "ton toi thieu", "ton kho toi thieu", "dinh muc ton"),
    DESCRIPTION("Mô tả", false, "mo ta", "ghi chu");

    private final String label;
    private final boolean required;
    private final Set<String> aliases;

    ProductImportField(String label, boolean required, String... aliases) {
        this.label = label;
        this.required = required;
        this.aliases = Set.of(aliases);
    }

    public String label() {
        return label;
    }

    public boolean required() {
        return required;
    }

    public boolean matches(String headerKey) {
        return aliases.contains(headerKey);
    }

    // tiêu đề trong file mẫu: cột bắt buộc có dấu *
    public String templateHeader() {
        return required ? label + " *" : label;
    }

    // tên trường do FE/AI gửi lên; null khi không có trường đó
    public static ProductImportField byKey(String key) {
        for (ProductImportField field : values()) {
            if (field.name().equals(key)) {
                return field;
            }
        }
        return null;
    }
}
