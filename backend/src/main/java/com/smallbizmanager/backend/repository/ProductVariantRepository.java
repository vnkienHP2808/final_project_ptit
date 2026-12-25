package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

import jakarta.persistence.LockModeType;

import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.ProductVariant;

public interface ProductVariantRepository extends JpaRepository<ProductVariant, Long> {

    List<ProductVariant> findByProduct_IdAndIsDeletedFalse(Long productId);
    List<ProductVariant> findByIsDeletedFalse();

    // khóa các dòng variant để 2 phiếu cùng variant không tính giá vốn trùng nhau
    // chỉ dùng khi phiếu hoàn thành
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT v FROM ProductVariant v WHERE v.id IN :ids ORDER BY v.id")
    List<ProductVariant> findByIdInForUpdate(@Param("ids") Collection<Long> ids);

    // khóa các biến thể của sản phẩm khi sửa/xóa: chờ phiếu nhập/hàng trả đang tính giá vốn xong,
    // đọc giá vốn và tồn mới nhất rồi mới ghi, không ghi đè giá vốn cũ lên giá vừa tính.
    // ORDER BY id để mọi nơi khóa theo cùng thứ tự, tránh deadlock
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT v FROM ProductVariant v WHERE v.product.id = :productId AND v.isDeleted = false ORDER BY v.id")
    List<ProductVariant> findActiveByProductIdForUpdate(@Param("productId") Long productId);

    List<ProductVariant> findBySkuIn(Collection<String> skus);
    List<ProductVariant> findByBarcodeIn(Collection<String> barcodes);

    boolean existsBySku(String sku);

    boolean existsByBarcode(String barcode);

    // số lớn nhất của SKU tự sinh "SP-xxxxx" khi nhập sản phẩm từ file (CodeGenerator đồng bộ lại sequence theo số này)
    @Query(value = "SELECT MAX(CAST(SUBSTRING(sku, 4) AS INTEGER)) FROM product_variants WHERE sku ~ '^SP-[0-9]{1,9}$'",
            nativeQuery = true)
    Integer findMaxGeneratedSkuNumber();

    // số thứ tự lớn nhất của mã vạch nội bộ 290 + 9 chữ số + chữ số kiểm tra
    @Query(value = "SELECT MAX(CAST(SUBSTRING(barcode, 4, 9) AS INTEGER)) FROM product_variants "
            + "WHERE barcode ~ '^290[0-9]{10}$'", nativeQuery = true)
    Integer findMaxGeneratedBarcodeNumber();
    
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

    // tồn theo kho
    @Query(value = """
            SELECT variant_id, SUM(quantity)
            FROM stock_movements
            WHERE variant_id IN :ids AND warehouse_id = :warehouseId
            GROUP BY variant_id
            """, nativeQuery = true)
    List<Object[]> findStockByVariantIdsAndWarehouse(
            @Param("ids") List<Long> ids,
            @Param("warehouseId") Long warehouseId);

    @Query(value = """
            SELECT pv.product_id, SUM(sm.quantity)
            FROM stock_movements sm JOIN product_variants pv ON pv.id = sm.variant_id
            WHERE pv.product_id IN :ids
            GROUP BY pv.product_id
            """, nativeQuery = true)
    List<Object[]> findStockByProductIds(@Param("ids") List<Long> ids);
    
    @EntityGraph(attributePaths = {"product.taxCategory", "product.category"})
    List<ProductVariant> findByIdIn(List<Long> ids);

    @EntityGraph(attributePaths = {"product", "product.taxCategory"})
    @Query("SELECT pv FROM ProductVariant pv WHERE pv.barcode = :code AND pv.isDeleted = FALSE")
    Optional<ProductVariant> findByBarcodeExact(@Param("code") String code);

    @EntityGraph(attributePaths = {"product", "product.taxCategory"})
    @Query("SELECT pv FROM ProductVariant pv WHERE pv.sku = :sku AND pv.isDeleted = FALSE")
    Optional<ProductVariant> findBySkuExact(@Param("sku") String sku);

    // Tổng giá trị tồn kho theo giá vốn (tồn = tổng quantity trong stock_movements).
    @Query(value = """
            SELECT COALESCE(SUM(stock.qty * pv.cost_price), 0)
            FROM product_variants pv
            JOIN products p ON p.id = pv.product_id
            JOIN (SELECT variant_id, SUM(quantity) AS qty
                  FROM stock_movements
                  GROUP BY variant_id) stock ON stock.variant_id = pv.id
            WHERE pv.is_deleted = FALSE
              AND p.is_deleted = FALSE
            """, nativeQuery = true)
    BigDecimal sumInventoryValue();

    // Tổng số biến thể sắp hết (tồn <= tồn tối thiểu), không giới hạn top hiển thị.
    @Query(value = """
            SELECT COUNT(*)
            FROM product_variants pv
            JOIN products p ON p.id = pv.product_id
            LEFT JOIN (SELECT variant_id, SUM(quantity) AS qty
                       FROM stock_movements
                       GROUP BY variant_id) stock ON stock.variant_id = pv.id
            WHERE pv.is_deleted = FALSE
              AND p.is_deleted = FALSE
              AND COALESCE(stock.qty, 0) <= pv.minimum_stock
            """, nativeQuery = true)
    long countLowStockItems();

    // Biến thể sắp hết: tồn <= tồn tối thiểu (kể cả biến thể chưa có phát sinh kho, tồn = 0).
    @Query(value = """
            SELECT pv.id AS variantId, pv.sku AS sku, pv.variant_name AS variantName,
                   p.name AS productName,
                   COALESCE(stock.qty, 0) AS stock, pv.minimum_stock AS minimumStock
            FROM product_variants pv
            JOIN products p ON p.id = pv.product_id
            LEFT JOIN (SELECT variant_id, SUM(quantity) AS qty
                       FROM stock_movements
                       GROUP BY variant_id) stock ON stock.variant_id = pv.id
            WHERE pv.is_deleted = FALSE
              AND p.is_deleted = FALSE
              AND COALESCE(stock.qty, 0) <= pv.minimum_stock
            ORDER BY COALESCE(stock.qty, 0)
            """, nativeQuery = true)
    List<LowStockRow> findLowStockItems(Pageable pageable);

    interface LowStockRow {
        Long getVariantId();
        String getSku();
        String getVariantName();
        String getProductName();
        BigDecimal getStock();
        BigDecimal getMinimumStock();
    }
}
