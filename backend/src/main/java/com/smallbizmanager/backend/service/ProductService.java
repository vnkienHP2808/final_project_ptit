package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.response.ProductDetailResponse;
import com.smallbizmanager.backend.dto.response.ProductSumary;
import com.smallbizmanager.backend.dto.response.ProductVariantSumary;
import com.smallbizmanager.backend.entity.Product;
import com.smallbizmanager.backend.entity.ProductVariant;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.ProductRepository;
import com.smallbizmanager.backend.repository.ProductVariantRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class ProductService {

    ProductRepository productRepository;
    ProductVariantRepository productVariantRepository;

    @Transactional(readOnly = true)
    public Page<ProductSumary> getProducts(String search, Long categoryId, Pageable pageable) {
        String keyword = (search == null || search.isBlank())
                ? null
                : "%" + search.trim().toLowerCase() + "%";

        Page<Product> page = productRepository.searchProducts(keyword, categoryId, pageable);

        List<Long> ids = page.map(Product::getId).toList();
        Map<Long, Long> variantCounts = ids.isEmpty() 
                ? Map.of()
                : productVariantRepository.countVariantsByProductIds(ids).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> ((Number) row[1]).longValue()
                            )
                        );
        Map<Long, BigDecimal> stocks = ids.isEmpty() 
                ? Map.of()
                : productVariantRepository.findStockByProductIds(ids).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]
                            )
                        );

        return page.map(product -> toSummary(
                product,
                variantCounts.getOrDefault(product.getId(), 0L),
                stocks.getOrDefault(product.getId(), BigDecimal.ZERO)
            )
        );
    }

    @Transactional(readOnly = true)
    public ProductDetailResponse getProductDetail(Long id) {
        Product product = productRepository.findWithDetailsById(id)
                .orElseThrow(() -> new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND));
        
        if (Boolean.TRUE.equals(product.getIsDeleted())) {
            throw new AppException("PRODUCT_NOT_FOUND", "Không tìm thấy sản phẩm", HttpStatus.NOT_FOUND);
        }

        List<ProductVariant> variants = productVariantRepository.findByProduct_IdAndIsDeletedFalse(id);
        List<Long> variantIds = variants.stream().map(ProductVariant::getId).toList();
        Map<Long, BigDecimal> stocks = variantIds.isEmpty() 
                ? Map.of()
                : productVariantRepository.findStockByVariantIds(variantIds).stream()
                        .collect(Collectors.toMap(
                                row -> ((Number) row[0]).longValue(),
                                row -> (BigDecimal) row[1]
                            )
                        );

        ProductSumary summary = toSummary(
                product,
                (long) variants.size(),
                stocks.values()
                    .stream()
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
                );
                        
        List<ProductVariantSumary> variantSummaries = variants.stream()
                .map(variant -> new ProductVariantSumary(
                        variant.getId(),
                        variant.getSku(),
                        variant.getBarcode(),
                        variant.getVariantName(),
                        product.getUnit(),
                        variant.getAttributes(),
                        variant.getCostPrice(),
                        variant.getSalePrice(),
                        stocks.get(variant.getId())))
                .toList();

        return new ProductDetailResponse(summary, variantSummaries);
    }

    private ProductSumary toSummary(Product product, Long totalVariant, BigDecimal totalQuantity) {
        return new ProductSumary(
                product.getId(),
                product.getName(),
                product.getDescription(),
                product.getUnit(),
                product.getCategory() != null ? product.getCategory().getName() : null,
                product.getTaxCategory() != null ? product.getTaxCategory().getName() : null,
                product.getTaxCategory() != null ? product.getTaxCategory().getRate() : null,
                totalVariant,
                totalQuantity);
    }
}
