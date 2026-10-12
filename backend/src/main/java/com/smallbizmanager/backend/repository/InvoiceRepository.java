package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentStatus;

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

    long countByCustomer_IdAndPaymentStatusNotAndStatus(
            Long customerId, PaymentStatus paymentStatus, InvoiceStatus status);

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 12) AS INTEGER)) FROM invoices WHERE code LIKE :prefix", nativeQuery = true)
    Integer findMaxCodeNumberForDatePrefix(@Param("prefix") String prefixPattern);

    boolean existsByCode(String code);

    // Query native nên phải nhận String: nếu truyền enum thì Hibernate bind thành
    // số thứ tự (smallint) làm Postgres báo lỗi (đã 500 khi test docker). Các query
    // native khác trong repo (PurchaseOrder, Supplier) cũng dùng String; chỉ JPQL
    // mới truyền enum được.
    // Doanh thu thuần trong kỳ: SALE cộng, RETURN trừ (chỉ hóa đơn COMPLETED)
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

    @Query(value = """
            SELECT COUNT(*)
            FROM invoices i
            WHERE i.status = :completed
              AND i.created_at >= :from
              AND i.created_at < :to
            """, nativeQuery = true)
    long countCompleted(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed);

    // Giá vốn thuần trong kỳ: số lượng bán * giá vốn (RETURN trừ)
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

    // Tổng phải thu: hóa đơn SALE đã COMPLETED còn nợ (total_amount > paid_amount)
    @Query(value = """
            SELECT COALESCE(SUM(i.total_amount - i.paid_amount), 0)
            FROM invoices i
            WHERE i.type = :sale
              AND i.status = :completed
              AND i.payment_status <> :paid
              AND i.total_amount > i.paid_amount
            """, nativeQuery = true)
    BigDecimal sumReceivableTotal(
            @Param("sale") String sale,
            @Param("completed") String completed,
            @Param("paid") String paid);

    @Query(value = """
            SELECT COUNT(*)
            FROM invoices i
            WHERE i.type = :sale
              AND i.status = :completed
              AND i.payment_status <> :paid
              AND i.total_amount > i.paid_amount
            """, nativeQuery = true)
    long countReceivable(
            @Param("sale") String sale,
            @Param("completed") String completed,
            @Param("paid") String paid);

    // Doanh thu + giá vốn từng ngày (đơn không có biến thể vẫn tính doanh thu, cogs = 0)
    // created_at lưu theo UTC nên quy về ngày +07 khi group (server/DB đều chạy UTC,
    // hệ thống chỉ phục vụ Asia/Ho_Chi_Minh) — hóa đơn 00:00-06:59 không bị lệch sang hôm trước
    @Query(value = """
            SELECT CAST((i.created_at AT TIME ZONE 'UTC') AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE) AS day,
                   COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN i.total_amount
                                     WHEN i.type = 'RETURN' THEN -i.total_amount
                                     ELSE 0 END), 0) AS revenue,
                   COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN ii.quantity * pv.cost_price
                                     WHEN i.type = 'RETURN' THEN -ii.quantity * pv.cost_price
                                     ELSE 0 END), 0) AS cogs,
                   COUNT(DISTINCT i.id) AS orderCount
            FROM invoices i
            LEFT JOIN invoice_items ii ON ii.invoice_id = i.id
            LEFT JOIN product_variants pv ON pv.id = ii.variant_id
            WHERE i.status = :completed
              AND i.created_at >= :from
              AND i.created_at < :to
            GROUP BY CAST((i.created_at AT TIME ZONE 'UTC') AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE)
            ORDER BY day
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
