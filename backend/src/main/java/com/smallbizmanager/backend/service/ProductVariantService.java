package com.smallbizmanager.backend.service;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.VariantPosResponse;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.ProductVariantRepository;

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

    @Transactional(readOnly = true)
    public VariantPosResponse getVariantPos(String code) {
        if (code == null || code.isBlank()) {
            throw new AppException("VARIANT_NOT_FOUND", "Sản phẩm không tồn tại", HttpStatus.NOT_FOUND);
        }

        String cleanCode = code.trim();

        ProductVariant variant = productVariantRepository.findByBarcodeExact(cleanCode)
                .orElseGet(() -> 
                    // không thấy barcode → thử sku
                    productVariantRepository.findBySkuExact(cleanCode)
                            .orElseThrow(() -> new AppException("VARIANT_NOT_FOUND", "Sản phẩm không tồn tại", HttpStatus.NOT_FOUND))
                );

        return new VariantPosResponse(
                variant.getId(),
                variant.getSku(),
                variant.getVariantName(),
                variant.getSalePrice(),
                variant.getProduct().getUnit(),
                variant.getProduct().getMaxDiscountRate(),
                variant.getProduct().getTaxCategory().getRate()
        );
    }
}
