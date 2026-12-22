package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;

import jakarta.persistence.LockModeType;

public interface InvoiceRepository extends JpaRepository<Invoice, Long>, JpaSpecificationExecutor<Invoice> {

    Page<Invoice> findByCustomer_Id(Long customerId, Pageable pageable);
    List<Invoice> findByOriginalInvoice_IdAndTypeOrderByCreatedAtDesc(Long originalInvoiceId, InvoiceType type);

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

    // Hủy loạt đơn chuyển khoản DRAFT quá hạn bằng một câu UPDATE có điều kiện
    // Đơn đang bị khóa bởi webhook (đã COMPLETED) sẽ không còn khớp điều kiện status = DRAFT nên không bị ghi đè
    @Modifying
    @Query("""
            UPDATE Invoice i SET i.status = :cancelled
            WHERE i.status = :draft AND i.paymentMethod = :method AND i.createdAt < :before
            """)
    int cancelExpiredDrafts(
            @Param("cancelled") InvoiceStatus cancelled,
            @Param("draft") InvoiceStatus draft,
            @Param("method") PaymentMethod method,
            @Param("before") Instant before);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT i FROM Invoice i WHERE i.code = :code")
    Optional<Invoice> findByCodeForUpdate(@Param("code") String code);

    // Query native nhận String để tránh Hibernate bind enum thành số thứ tự.
    // Doanh thu thuần trong kỳ: SALE cộng, RETURN trừ (chỉ hóa đơn COMPLETED).
    // includeVat = false (kê khai GTGT theo phương pháp khấu trừ): bỏ tiền thuế GTGT của hóa đơn,
    // vì đó là khoản thu hộ phải nộp lại; true (trực tiếp trên doanh thu): lấy cả tổng tiền khách trả.
    @Query(value = """
            SELECT COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN 1
                                     WHEN i.type = 'RETURN' THEN -1
                                     ELSE 0 END
                                * (i.total_amount - CASE WHEN :includeVat THEN 0
                                                         ELSE COALESCE(i.tax_amount, 0) END)), 0)
            FROM invoices i
            WHERE i.status = :completed
              AND i.created_at >= :from
              AND i.created_at < :to
            """, nativeQuery = true)
    BigDecimal sumNetRevenue(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed,
            @Param("includeVat") boolean includeVat);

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
            SELECT COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN ii.quantity * COALESCE(ii.unit_cost, pv.cost_price)
                                     WHEN i.type = 'RETURN' THEN -ii.quantity * COALESCE(ii.unit_cost, pv.cost_price)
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

    // Doanh thu + giá vốn từng ngày (includeVat như sumNetRevenue). Tính doanh thu theo từng hóa đơn trước rồi mới
    // cộng theo ngày để hóa đơn nhiều dòng không bị nhân đôi doanh thu.
    // created_at lưu UTC nên quy về ngày +07 khi group.
    @Query(value = """
            SELECT daily.day AS day,
                   COALESCE(SUM(daily.revenue), 0) AS revenue,
                   COALESCE(SUM(daily.cogs), 0) AS cogs,
                   COUNT(CASE WHEN daily.type = 'SALE' THEN 1 END) AS orderCount
            FROM (
                SELECT i.id AS invoiceId,
                       i.type AS type,
                       CAST((i.created_at AT TIME ZONE 'UTC') AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE) AS day,
                       CASE WHEN i.type = 'SALE' THEN 1
                            WHEN i.type = 'RETURN' THEN -1
                            ELSE 0 END
                       * (i.total_amount - CASE WHEN :includeVat THEN 0
                                                ELSE COALESCE(i.tax_amount, 0) END) AS revenue,
                       COALESCE(SUM(CASE WHEN i.type = 'SALE' THEN ii.quantity * COALESCE(ii.unit_cost, pv.cost_price)
                                         WHEN i.type = 'RETURN' THEN -ii.quantity * COALESCE(ii.unit_cost, pv.cost_price)
                                         ELSE 0 END), 0) AS cogs
                FROM invoices i
                LEFT JOIN invoice_items ii ON ii.invoice_id = i.id
                LEFT JOIN product_variants pv ON pv.id = ii.variant_id
                WHERE i.status = :completed
                  AND i.created_at >= :from
                  AND i.created_at < :to
                GROUP BY i.id, i.type, i.total_amount, i.tax_amount, i.created_at
            ) daily
            GROUP BY daily.day
            ORDER BY daily.day
            """, nativeQuery = true)
    List<DailyRevenueRow> sumRevenueByDay(
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("completed") String completed,
            @Param("includeVat") boolean includeVat);

    interface DailyRevenueRow {
        LocalDate getDay();
        BigDecimal getRevenue();
        BigDecimal getCogs();
        Long getOrderCount();
    }
}
