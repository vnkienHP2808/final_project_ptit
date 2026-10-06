package com.smallbizmanager.backend.repository;

import java.time.LocalDate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.PurchaseOrder;

public interface PurchaseOrderRepository extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findBySupplier_Id(Long supplierId, Pageable pageable);

    boolean existsByCode(String code);

    // đồng bộ lại Redis khi lệch DB
    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 13) AS INTEGER)) FROM purchase_orders WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxSequenceForDatePrefix(@Param("prefix") String prefixPattern);

    @EntityGraph(attributePaths = {"warehouse", "supplier"})
    @Query(value = """
            SELECT po FROM PurchaseOrder
            WHERE (:supplierId IS NULL OR po.supplier.id = :supplierId)
            AND (:date IS NULL OR po.date = :date)
            """,
        countQuery = """
            SELECT COUNT(po) FROM PurchaseOrder
            WHERE (:supplierId IS NULL OR po.supplier.id = :supplierId)
            AND (:date IS NULL OR po.date = :date)
                """)
    Page<PurchaseOrder> getListPurchaseOrder(
        @Param("supplierId") Long supplierId, 
        @Param("date") LocalDate date, 
        Pageable pageable); 
}
