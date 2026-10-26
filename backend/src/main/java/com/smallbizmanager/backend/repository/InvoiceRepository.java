package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.persistence.LockModeType;

public interface InvoiceRepository extends JpaRepository<Invoice, Long>{

    Page<Invoice> findByCustomer_Id(Long customerId, Pageable pageable);

    // mức thuế có đang dùng trong hóa đơn nào
    @Query(value = "SELECT COUNT(*) > 0 FROM invoice_items WHERE tax_category_id = :id", nativeQuery = true)
    boolean existsByItemsTaxCategoryId(@Param("id") Long id);

    @Query(value = """
            SELECT invoice_id, COUNT(*) FROM invoice_items
            WHERE invoice_id IN :ids
            GROUP BY invoice_id""", nativeQuery = true)
    List<Object[]> findCountItemsByInvoiceIds(@Param("ids") List<Long> ids);

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 11) AS INTEGER)) FROM invoices WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxCodeNumberForDatePrefix(@Param("prefix") String prefixPattern);

    boolean existsByCode(String code);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT i FROM Invoice i WHERE i.id = :id")
    Optional<Invoice> findByIdForUpdate(@Param("id") Long id);
    
    Optional<Invoice> findByCode(String code);

    // lịch sử hóa đơn toàn cửa hàng
    @Query("""
            SELECT i FROM Invoice i
            WHERE (:from IS NULL OR i.createdAt >= :from)
              AND (:to IS NULL OR i.createdAt < :to)
              AND (:customerId IS NULL OR i.customer.id = :customerId)
              AND (:paymentMethod IS NULL OR i.paymentMethod = :paymentMethod)
            ORDER BY i.createdAt DESC
            """)
    Page<Invoice> findInvoices(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("customerId") Long customerId,
            @Param("paymentMethod") PaymentMethod paymentMethod,
            Pageable pageable);

    // DRAFT quá hạn (dọn định kỳ)
    List<Invoice> findByStatusAndPaymentMethodAndCreatedAtBefore(
            InvoiceStatus status,
            PaymentMethod paymentMethod,
            Instant before);

    // Query native nhận String để tránh Hibernate bind enum thành số thứ tự.
    // Doanh thu thuần trong kỳ: SALE cộng, RETURN trừ (chỉ hóa đơn COMPLETED).
    @Query(value = """
            SELECT COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN i.total_amount
                                     WHEN i.type = 'RETURN' THEN -i.total_amount
                                     ELSE 0 END), 0)
            FROM invoices i
            WHERE i.status = :completed
              AND i.created_at >= :from
              AND i.created_at < :to
            """, nativeQuery = true)
    BigDecimal sumNetRevenue(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed);

    // Số đơn bán hoàn thành trong kỳ; hóa đơn trả hàng không tính vào orderCount.
    @Query(value = """
            SELECT COUNT(*)
            FROM invoices i
            WHERE i.status = :completed
              AND i.type = 'SALE'
              AND i.created_at >= :from
              AND i.created_at < :to
            """, nativeQuery = true)
    long countCompleted(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed);

    // Giá vốn thuần trong kỳ: số lượng bán * giá vốn (RETURN trừ).
    @Query(value = """
            SELECT COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN ii.quantity * pv.cost_price
                                     WHEN i.type = 'RETURN' THEN -ii.quantity * pv.cost_price
                                     ELSE 0 END), 0)
            FROM invoice_items ii
            JOIN invoices i ON i.id = ii.invoice_id
            JOIN product_variants pv ON pv.id = ii.variant_id
            WHERE i.status = :completed
              AND i.created_at >= :from
              AND i.created_at < :to
            """, nativeQuery = true)
    BigDecimal sumNetCogs(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed);

    // Doanh thu + giá vốn từng ngày. Tính doanh thu theo từng hóa đơn trước rồi mới
    // cộng theo ngày để hóa đơn nhiều dòng không bị nhân đôi doanh thu.
    // created_at lưu UTC nên quy về ngày +07 khi group.
    @Query(value = """
            SELECT daily.day AS day,
                   COALESCE(SUM(daily.revenue), 0) AS revenue,
                   COALESCE(SUM(daily.cogs), 0) AS cogs,
                   COUNT(*) AS orderCount
            FROM (
                SELECT i.id AS invoiceId,
                       CAST((i.created_at AT TIME ZONE 'UTC') AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE) AS day,
                       CASE WHEN i.type = 'SALE' THEN i.total_amount
                            WHEN i.type = 'RETURN' THEN -i.total_amount
                            ELSE 0 END AS revenue,
                       COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN ii.quantity * pv.cost_price
                                         WHEN i.type = 'RETURN' THEN -ii.quantity * pv.cost_price
                                         ELSE 0 END), 0) AS cogs
                FROM invoices i
                LEFT JOIN invoice_items ii ON ii.invoice_id = i.id
                LEFT JOIN product_variants pv ON pv.id = ii.variant_id
                WHERE i.status = :completed
                  AND i.created_at >= :from
                  AND i.created_at < :to
                GROUP BY i.id, i.type, i.total_amount, i.created_at
            ) daily
            GROUP BY daily.day
            ORDER BY daily.day
            """, nativeQuery = true)
    List<DailyRevenueRow> sumRevenueByDay(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed);

    interface DailyRevenueRow {
        LocalDate getDay();
        BigDecimal getRevenue();
        BigDecimal getCogs();
        Long getOrderCount();
    }
}
