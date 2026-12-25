package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.VariantPosResponse;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.ProductVariantRepository;
import com.smallbizmanager.backend.repository.WarehouseRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service 
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Slf4j
public class ProductVariantService {

    ProductVariantRepository productVariantRepository;
    WarehouseRepository warehouseRepository;

    @Transactional(readOnly = true)
    public VariantPosResponse getVariantPos(String code, Long warehouseId) {
        if (code == null || code.isBlank()) {
            throw new AppException("VARIANT_NOT_FOUND", "Sản phẩm không tồn tại", HttpStatus.NOT_FOUND);
        }
        if (warehouseId == null || !warehouseRepository.existsById(warehouseId)) {
            throw new AppException("WAREHOUSE_NOT_FOUND", "Kho không tồn tại", HttpStatus.NOT_FOUND);
        }

        String cleanCode = code.trim();

        ProductVariant variant = productVariantRepository.findByBarcodeExact(cleanCode)
                .orElseGet(() -> 
                    // không thấy barcode → thử sku
                    productVariantRepository.findBySkuExact(cleanCode)
                            .orElseThrow(() -> new AppException("VARIANT_NOT_FOUND", "Sản phẩm không tồn tại", HttpStatus.NOT_FOUND))
                );

        Product product = variant.getProduct();
        if (product == null) {
            throw new AppException("PRODUCT_NOT_FOUND", "Sản phẩm gốc không tồn tại", HttpStatus.NOT_FOUND);
        }
        TaxCategory taxCategory = product.getTaxCategory();
        if (taxCategory == null) {
            throw new AppException("TAX_CATEGORY_NOT_FOUND", "Sản phẩm chưa cấu hình mức thuế", HttpStatus.BAD_REQUEST);
        }

        BigDecimal instock = productVariantRepository
                .findStockByVariantIdsAndWarehouse(List.of(variant.getId()), warehouseId)
                .stream()
                .findFirst()
                .map(row -> row[1] != null ? (BigDecimal) row[1] : BigDecimal.ZERO)
                .orElse(BigDecimal.ZERO);

        return new VariantPosResponse(
                variant.getId(),
                variant.getSku(),
                variant.getBarcode(),
                variant.getVariantName(),
                variant.getSalePrice(),
                product.getUnit(),
                product.getMaxDiscountRate(),
                taxCategory.getRate(),
                instock
        );
    }
}
