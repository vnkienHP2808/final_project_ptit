package com.smallbizmanager.backend.repository;

import java.util.Collection;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.ProductVariant;

public interface ProductVariantRepository extends JpaRepository<ProductVariant, Long> {

    List<ProductVariant> findByProduct_IdAndIsDeletedFalse(Long productId);

    List<ProductVariant> findBySkuIn(Collection<String> skus);
    List<ProductVariant> findByBarcodeIn(Collection<String> barcodes);
    
    @Query(value = """
            SELECT product_id, COUNT(*)
            FROM product_variants
            WHERE product_id IN :ids AND is_deleted = false
            GROUP BY product_id
            """, nativeQuery = true)
    List<Object[]> countVariantsByProductIds(@Param("ids") List<Long> ids);

    @Query(value = """
            SELECT variant_id, SUM(quantity)
            FROM stock_movements
            WHERE variant_id IN :ids
            GROUP BY variant_id
            """, nativeQuery = true)
    List<Object[]> findStockByVariantIds(@Param("ids") List<Long> ids);

    @Query(value = """
            SELECT pv.product_id, SUM(sm.quantity)
            FROM stock_movements sm JOIN product_variants pv ON pv.id = sm.variant_id
            WHERE pv.product_id IN :ids
            GROUP BY pv.product_id
            """, nativeQuery = true)
    List<Object[]> findStockByProductIds(@Param("ids") List<Long> ids);
}
