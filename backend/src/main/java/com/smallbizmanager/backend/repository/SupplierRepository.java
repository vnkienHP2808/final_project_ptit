package com.smallbizmanager.backend.repository;


import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.SupplierStatus;

public interface SupplierRepository extends JpaRepository<Supplier, Long>{
    boolean existsByCode(String code);

    @Query(value = """
        SELECT s FROM Supplier s
        WHERE (:search IS NULL
                OR LOWER(s.name) LIKE :search
                OR LOWER(s.email) LIKE :search
                OR LOWER(s.code) LIKE :search
                OR s.phone LIKE :search)
            AND (:status IS NULL OR s.status = :status)
        """,
        countQuery = """
                SELECT COUNT(s) FROM Supplier s
                WHERE (:search IS NULL
                    OR LOWER(s.name) LIKE :search
                    OR LOWER(s.email) LIKE :search
                    OR LOWER(s.code) LIKE :search
                    OR s.phone LIKE :search)
                AND (:status IS NULL OR s.status = :status)
            """)
    Page<Supplier> getListSuppliers(String search, SupplierStatus status, Pageable pageable);

    // nợ từ phiếu nhập: phiếu COMPLETED chưa trả hết.
    @Query("""
            SELECT po.supplier.id, SUM(po.totalAmount - po.paidAmount)
            FROM PurchaseOrder po
            WHERE po.supplier.id IN :ids
              AND po.paymentStatus <> :paid
              AND po.status = :completed
            GROUP BY po.supplier.id
            """)
    List<Object[]> findOrderDebtsBySupplierIds(
            @Param("ids") List<Long> ids,
            @Param("paid") PaymentStatus paid,
            @Param("completed") PurchaseOrderStatus completed);

    boolean existsByTaxCode(String taxCode);

    boolean existsByTaxCodeAndIdNot(String taxCode, Long id);
    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 4) AS INTEGER)) FROM suppliers WHERE code ~ '^NCC-[0-9]+$'", nativeQuery = true)
    Integer findMaxCodeNumber();
}
