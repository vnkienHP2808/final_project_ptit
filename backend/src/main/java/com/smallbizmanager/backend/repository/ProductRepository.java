package com.smallbizmanager.backend.repository;

import java.util.Optional;

import jakarta.persistence.LockModeType;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Product;

public interface ProductRepository extends JpaRepository<Product, Long>{
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT p FROM Product p WHERE p.id = :id")
    Optional<Product> findByIdForUpdate(@Param("id") Long id);

    boolean existsByTaxCategory_Id(Long taxCategoryId);
    boolean existsByTaxCategory_IdAndIsDeletedFalse(Long taxCategoryId);

    @EntityGraph(attributePaths = {"category", "taxCategory"})
    Optional<Product> findWithDetailsById(Long id);

    @EntityGraph(attributePaths = {"category", "taxCategory"})
    @Query(value = """
            SELECT DISTINCT p FROM Product p
            LEFT JOIN ProductVariant v ON v.product = p AND v.isDeleted = false
            WHERE p.isDeleted = false
              AND (:keyword IS NULL
                OR LOWER(p.name) LIKE :keyword
                OR LOWER(v.sku) LIKE :keyword)
              AND (:categoryId IS NULL OR p.category.id = :categoryId)
            """,
            countQuery = """
            SELECT COUNT(DISTINCT p) FROM Product p
            LEFT JOIN ProductVariant v ON v.product = p AND v.isDeleted = false
            WHERE p.isDeleted = false
              AND (:keyword IS NULL
                OR LOWER(p.name) LIKE :keyword
                OR LOWER(v.sku) LIKE :keyword)
              AND (:categoryId IS NULL OR p.category.id = :categoryId)
            """)
    Page<Product> searchProducts(
            @Param("keyword") String keyword,
            @Param("categoryId") Long categoryId,
            Pageable pageable);
}
