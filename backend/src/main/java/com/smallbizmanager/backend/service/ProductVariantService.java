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
    public VariantPosResponse getVariantPos(String keysearch){
        String keyword = (keysearch == null || keysearch.isBlank())
                ? null
                : "%" + keysearch.trim().toLowerCase() + "%";
        
        ProductVariant productVariant = productVariantRepository.findByKeyword(keyword)
                .orElseThrow(() -> new AppException("VARIANT_NOT_FOUND", "Sản phẩm không tồn tại", HttpStatus.NOT_FOUND));
        
        return new VariantPosResponse(
            productVariant.getId(),
            productVariant.getSku(),
            productVariant.getVariantName(),
            productVariant.getSalePrice(),
            productVariant.getProduct().getUnit(),
            productVariant.getProduct().getMaxDiscountRate(),
            productVariant.getProduct().getTaxCategory().getRate()
        );
    }
}
