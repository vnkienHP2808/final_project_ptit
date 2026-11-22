package com.smallbizmanager.backend.service.ai;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.TaxCategory;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.TaxCategoryRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Luồng 2: AI không ghi DB ERP; kế toán xác nhận cảnh báo thì Java đổi loại thuế của sản phẩm theo "apply" của AI.
@Service
@RequiredArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
public class ProductTaxApplier {

    ProductRepository productRepository;
    TaxCategoryRepository taxCategoryRepository;

    public boolean taxCategoryExists(Long taxCategoryId) {
        return taxCategoryId != null && taxCategoryRepository.existsById(taxCategoryId);
    }

    // Trả null khi đã đổi; ngược lại là lý do không đổi được (sản phẩm đã xoá, loại thuế không còn).
    @Transactional
    public String apply(Long productId, Long taxCategoryId) {
        Product product = productRepository.findById(productId).orElse(null);
        if (product == null || Boolean.TRUE.equals(product.getIsDeleted())) {
            return "Sản phẩm #" + productId + " không còn trong hệ thống";
        }
        TaxCategory taxCategory = taxCategoryRepository.findById(taxCategoryId).orElse(null);
        if (taxCategory == null) {
            return "Loại thuế #" + taxCategoryId + " không còn trong hệ thống";
        }
        product.setTaxCategory(taxCategory);
        productRepository.save(product);
        return null;
    }
}
