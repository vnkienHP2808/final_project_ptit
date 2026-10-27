package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.CategoryRequest;
import com.smallbizmanager.backend.dto.response.CategoryResponse;
import com.smallbizmanager.backend.entity.Category;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.CategoryRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class CategoryService {

    CategoryRepository categoryRepository;

    @Transactional(readOnly = true)
    public Page<CategoryResponse> getCategories(String search, Pageable pageable) {
        String keyword = search == null ? "" : search.trim().toLowerCase();

        return categoryRepository.search(keyword, pageable)
            .map(row -> {
                Category category = (Category) row[0];
                Long productCount = ((Number) row[1]).longValue();

                return toResponse(category, productCount);
            });
    }

    @Transactional
    public CategoryResponse createCategory(CategoryRequest request) {
        String name = request.name().trim();

        if (categoryRepository.existsByNameIgnoreCase(name)) {
            throw new AppException(
                    "CATEGORY_NAME_EXISTS",
                    "Tên nhóm hàng đã tồn tại",
                    HttpStatus.CONFLICT);
        }

        Category category = new Category();
        category.setName(name);
        category.setMaxDiscountRate(normalizeRate(request.maxDiscountRate()));

        Category saved = categoryRepository.saveAndFlush(category);

        return toResponse(saved, 0L);
    }

    @Transactional
    public CategoryResponse updateCategory(Long id, CategoryRequest request) {
        Category category = categoryRepository.findById(id)
                .orElseThrow(() -> new AppException(
                        "CATEGORY_NOT_FOUND",
                        "Không tìm thấy nhóm hàng",
                        HttpStatus.NOT_FOUND));

        String name = request.name().trim();

        if (categoryRepository.existsByNameIgnoreCaseAndIdNot(name, id)) {
            throw new AppException(
                    "CATEGORY_NAME_EXISTS",
                    "Tên nhóm hàng đã tồn tại",
                    HttpStatus.CONFLICT);
        }

        category.setName(name);
        category.setMaxDiscountRate(normalizeRate(request.maxDiscountRate()));

        Category saved = categoryRepository.saveAndFlush(category);

        return toResponse(saved, categoryRepository.countActiveProducts(id));
    }

    @Transactional
    public void deleteCategory(Long id) {
        Category category = categoryRepository.findById(id)
                .orElseThrow(() -> new AppException(
                        "CATEGORY_NOT_FOUND",
                        "Không tìm thấy nhóm hàng",
                        HttpStatus.NOT_FOUND));

        category.setIsDeleted(true);
        categoryRepository.save(category);
    }

    private BigDecimal normalizeRate(BigDecimal rate) {
        return rate == null ? null : rate.setScale(2, RoundingMode.HALF_UP);
    }

    private CategoryResponse toResponse(Category category, long productCount) {
        return new CategoryResponse(
                category.getId(),
                category.getName(),
                category.getMaxDiscountRate(),
                productCount,
                category.getCreatedAt(),
                category.getUpdatedAt());
    }
}