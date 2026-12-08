package com.smallbizmanager.backend.service.productimport;

import static com.smallbizmanager.backend.service.productimport.ProductImportField.BARCODE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.CATEGORY;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.COST_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.DESCRIPTION;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.MINIMUM_STOCK;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.NAME;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.SALE_PRICE;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.SKU;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.TAX;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.UNIT;
import static com.smallbizmanager.backend.service.productimport.ProductImportField.VARIANT_NAME;

import java.util.EnumSet;
import java.util.List;
import java.util.Set;

// Một dòng dữ liệu của file, chưa đọc số; rowNumber là số dòng như Excel hiển thị.
// numericFields: các cột lấy từ ô số thật của Excel (chữ dạng máy "2.125"), đọc thẳng, không theo quy tắc hàng nghìn.
public record RawProductRow(int rowNumber, String name, String variantName, String unit, String category,
        String tax, String sku, String barcode, String costPrice, String salePrice, String minimumStock,
        String description, Set<ProductImportField> numericFields) {

    // dòng csv/txt hoặc dữ liệu thử: mọi ô là chữ gõ tay
    public RawProductRow(int rowNumber, String name, String variantName, String unit, String category, String tax,
            String sku, String barcode, String costPrice, String salePrice, String minimumStock, String description) {
        this(rowNumber, name, variantName, unit, category, tax, sku, barcode, costPrice, salePrice, minimumStock,
                description, Set.of());
    }

    static RawProductRow of(int rowNumber, List<String> cells, ColumnMapping mapping, Set<Integer> numericColumns) {
        Set<ProductImportField> numeric = EnumSet.noneOf(ProductImportField.class);
        mapping.columns().forEach((field, column) -> {
            if (numericColumns.contains(column)) {
                numeric.add(field);
            }
        });
        return new RawProductRow(rowNumber,
                mapping.get(cells, NAME), mapping.get(cells, VARIANT_NAME), mapping.get(cells, UNIT),
                mapping.get(cells, CATEGORY), mapping.get(cells, TAX), mapping.get(cells, SKU),
                mapping.get(cells, BARCODE), mapping.get(cells, COST_PRICE), mapping.get(cells, SALE_PRICE),
                mapping.get(cells, MINIMUM_STOCK), mapping.get(cells, DESCRIPTION), Set.copyOf(numeric));
    }
}
