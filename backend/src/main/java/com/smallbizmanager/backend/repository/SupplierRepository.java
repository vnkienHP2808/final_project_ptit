package com.smallbizmanager.backend.repository;


import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import jakarta.persistence.LockModeType;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Supplier;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;
import com.smallbizmanager.backend.enums.SupplierStatus;

public interface SupplierRepository extends JpaRepository<Supplier, Long>{
    boolean existsByCode(String code);

    // khóa lại để xử lý tránh 2 request trả nợ nhà cung cấp, không overpay
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT s FROM Supplier s WHERE s.id = :id")
    Optional<Supplier> findByIdForUpdate(@Param("id") Long id);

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
              AND po.totalAmount > po.paidAmount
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

    @Query(value = """
            SELECT s.id, s.code, s.name,
                   (s.opening_balance + COALESCE(SUM(po.total_amount - po.paid_amount), 0)) AS totalDebt,
                   COALESCE(SUM(CASE WHEN po.due_date < CURRENT_DATE
                                 THEN po.total_amount - po.paid_amount
                                 ELSE 0 END), 0) AS overdueDebt,
                   s.opening_balance AS openingBalance,
                   COALESCE(SUM(po.total_amount - po.paid_amount), 0) AS orderDebt
            FROM suppliers s
            LEFT JOIN purchase_orders po ON po.supplier_id = s.id
              AND po.status = :completed
              AND po.payment_status <> :paid
            WHERE s.status = :active
              AND (:search IS NULL
                   OR LOWER(s.name) LIKE :search
                   OR LOWER(s.code) LIKE :search
                   OR s.phone LIKE :search)
            GROUP BY s.id, s.code, s.name, s.opening_balance
            HAVING (s.opening_balance + COALESCE(SUM(po.total_amount - po.paid_amount), 0)) > 0
            ORDER BY s.code
            """,
        countQuery = """
            SELECT COUNT(*) FROM (
                SELECT s.id
                FROM suppliers s
                LEFT JOIN purchase_orders po ON po.supplier_id = s.id
                  AND po.status = :completed
                  AND po.payment_status <> :paid
                WHERE s.status = :active
                  AND (:search IS NULL
                       OR LOWER(s.name) LIKE :search
                       OR LOWER(s.code) LIKE :search
                       OR s.phone LIKE :search)
                GROUP BY s.id, s.code, s.name, s.opening_balance
                HAVING (s.opening_balance + COALESCE(SUM(po.total_amount - po.paid_amount), 0)) > 0
            ) t
            """, nativeQuery = true)
    Page<SupplierDebtSummaryProjection> findSuppliersWithDebt(
            @Param("search") String search,
            @Param("completed") String completed,
            @Param("paid") String paid,
            @Param("active") String active,
            Pageable pageable);

    // Dashboard: top NCC còn nợ, sắp theo tổng nợ cuối kỳ giảm dần.
    // Page.getTotalElements() là tổng số NCC còn nợ, dùng cho tag đếm trên dashboard.
    @Query(value = """
            SELECT s.id, s.code, s.name,
                   s.opening_balance AS openingBalance,
                   COALESCE(SUM(po.total_amount - po.paid_amount), 0) AS orderDebt,
                   (s.opening_balance + COALESCE(SUM(po.total_amount - po.paid_amount), 0)) AS totalDebt,
                   COALESCE(SUM(CASE WHEN po.due_date < CURRENT_DATE
                                 THEN po.total_amount - po.paid_amount
                                 ELSE 0 END), 0) AS overdueDebt
            FROM suppliers s
            LEFT JOIN purchase_orders po ON po.supplier_id = s.id
              AND po.status = :completed
              AND po.payment_status <> :paid
            WHERE s.status = :active
            GROUP BY s.id, s.code, s.name, s.opening_balance
            HAVING (s.opening_balance + COALESCE(SUM(po.total_amount - po.paid_amount), 0)) > 0
            ORDER BY totalDebt DESC, s.code ASC
            """,
        countQuery = """
            SELECT COUNT(*) FROM (
                SELECT s.id
                FROM suppliers s
                LEFT JOIN purchase_orders po ON po.supplier_id = s.id
                  AND po.status = :completed
                  AND po.payment_status <> :paid
                WHERE s.status = :active
                GROUP BY s.id, s.opening_balance
                HAVING (s.opening_balance + COALESCE(SUM(po.total_amount - po.paid_amount), 0)) > 0
            ) t
            """, nativeQuery = true)
    Page<SupplierDebtSummaryProjection> findTopSuppliersWithDebt(
            @Param("completed") String completed,
            @Param("paid") String paid,
            @Param("active") String active,
            Pageable pageable);

    // Tổng dư nợ đầu kỳ của NCC (cộng vào phải trả dashboard).
    @Query(value = "SELECT COALESCE(SUM(s.opening_balance), 0) FROM suppliers s", nativeQuery = true)
    BigDecimal sumOpeningBalanceTotal();

    interface SupplierDebtSummaryProjection {
        Long getId();
        String getCode();
        String getName();
        BigDecimal getTotalDebt();
        BigDecimal getOverdueDebt();
        BigDecimal getOpeningBalance();
        BigDecimal getOrderDebt();
    }
}
