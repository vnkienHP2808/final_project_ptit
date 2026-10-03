package com.smallbizmanager.backend.repository;


import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.enums.SupplierStatus;

public interface SupplierRepository extends JpaRepository<Supplier, Long>{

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

    // nợ từ phiếu nhập, tính phiếu COMPLETED chưa trả hết
    @Query(value = """
            SELECT supplier_id, SUM(total_amount - paid_amount)
            FROM purchase_orders
            WHERE supplier_id IN :ids AND payment_status <> 'PAID' AND status = 'COMPLETED'
            GROUP BY supplier_id
            """, nativeQuery = true)
    List<Object[]> findOrderDebtsBySupplierIds(@Param("ids") List<Long> ids);

    boolean existsByTaxCode(String taxCode);

    boolean existsByTaxCodeAndIdNot(String taxCode, Long id);
}
