package com.smallbizmanager.backend.repository;

import java.time.LocalDate;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.PurchaseOrder;

public interface PurchaseOrderRepository extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findBySupplier_Id(Long supplierId, Pageable pageable);

    @EntityGraph(attributePaths = {"warehouse", "supplier"})
    @Query(value = """
            SELECT po FROM PurchaseOrder po
            WHERE po.supplier.id = COALESCE(:supplierId, po.supplier.id)
            AND po.date = COALESCE(:date, po.date)
            """,
        countQuery = """
            SELECT COUNT(po) FROM PurchaseOrder po
            WHERE po.supplier.id = COALESCE(:supplierId, po.supplier.id)
            AND po.date = COALESCE(:date, po.date)
                """)
    Page<PurchaseOrder> getListPurchaseOrder(
        @Param("supplierId") Long supplierId,
        @Param("date") LocalDate date,
        Pageable pageable);

    @EntityGraph(attributePaths = {"supplier", "warehouse"})
    Optional<PurchaseOrder> findWithDetailsById(Long id);

    boolean existsByCode(String code);

    // đồng bộ lại Redis khi lệch DB
    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 13) AS INTEGER)) FROM purchase_orders WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxSequenceForDatePrefix(@Param("prefix") String prefixPattern);
}
