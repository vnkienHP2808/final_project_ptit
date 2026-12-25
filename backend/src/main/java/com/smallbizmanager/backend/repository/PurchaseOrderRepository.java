package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import jakarta.persistence.LockModeType;

import com.smallbizmanager.backend.entity.PurchaseOrder;
import com.smallbizmanager.backend.enums.PaymentStatus;
import com.smallbizmanager.backend.enums.PurchaseOrderStatus;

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

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT po FROM PurchaseOrder po WHERE po.id = :id")
    Optional<PurchaseOrder> findByIdForUpdate(@Param("id") Long id);

    boolean existsByCode(String code);

    // đồng bộ lại Redis khi lệch DB
    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 13) AS INTEGER)) FROM purchase_orders WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxSequenceForDatePrefix(@Param("prefix") String prefixPattern);

    // fifo: lấy chưa trả hết, sắp xếp ngày cũ trước (khóa tránh 2 phiếu chi cùng lúc -> không overpay)
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @EntityGraph(attributePaths = {"supplier"})
    @Query("""
            SELECT po FROM PurchaseOrder po
            WHERE po.supplier.id = :supplierId
              AND po.status = :completed
              AND po.paymentStatus <> :paid
              AND po.totalAmount > po.paidAmount
            ORDER BY po.date ASC, po.id ASC
            """)
    List<PurchaseOrder> findDebtPosBySupplierOrderByDateAsc(
            @Param("supplierId") Long supplierId,
            @Param("completed") PurchaseOrderStatus completed,
            @Param("paid") PaymentStatus paid);

    @Query(value = """
            SELECT po.id, po.code, po.date, po.due_date, po.total_amount, po.paid_amount
            FROM purchase_orders po
            WHERE po.supplier_id = :supplierId
              AND po.status = :completed
              AND po.payment_status <> :paid
              AND po.total_amount > po.paid_amount
            ORDER BY po.date, po.id
            """, nativeQuery = true)
    List<SupplierDebtPoProjection> findDebtPosBySupplier(
            @Param("supplierId") Long supplierId,
            @Param("completed") String completed,
            @Param("paid") String paid);

    // Tổng phải trả từ phiếu nhập: phiếu COMPLETED còn nợ (dư đầu kỳ NCC tính riêng).
    @Query(value = """
            SELECT COALESCE(SUM(po.total_amount - po.paid_amount), 0)
            FROM purchase_orders po
            WHERE po.status = :completed
              AND po.payment_status <> :paid
              AND po.total_amount > po.paid_amount
            """, nativeQuery = true)
    BigDecimal sumRemainingTotal(
            @Param("completed") String completed,
            @Param("paid") String paid);

    @Query(value = """
            SELECT COUNT(*)
            FROM purchase_orders po
            WHERE po.status = :completed
              AND po.payment_status <> :paid
              AND po.total_amount > po.paid_amount
            """, nativeQuery = true)
    long countRemaining(
            @Param("completed") String completed,
            @Param("paid") String paid);

    // Nợ quá hạn: còn nợ + quá due_date (caller truyền ngày +07, DB chạy UTC).
    @Query(value = """
            SELECT COALESCE(SUM(po.total_amount - po.paid_amount), 0)
            FROM purchase_orders po
            WHERE po.status = :completed
              AND po.payment_status <> :paid
              AND po.total_amount > po.paid_amount
              AND po.due_date < :today
            """, nativeQuery = true)
    BigDecimal sumOverdueRemaining(
            @Param("completed") String completed,
            @Param("paid") String paid,
            @Param("today") LocalDate today);

    interface SupplierDebtPoProjection {
        Long getId();
        String getCode();
        LocalDate getDate();
        LocalDate getDueDate();
        BigDecimal getTotalAmount();
        BigDecimal getPaidAmount();
    }
}
