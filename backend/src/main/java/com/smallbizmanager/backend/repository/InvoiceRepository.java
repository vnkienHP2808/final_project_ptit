package com.smallbizmanager.backend.repository;

import java.time.Instant;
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

    // DRAFT quá hạn (dọn định kỳ)
    List<Invoice> findByStatusAndPaymentMethodAndCreatedAtBefore(
            InvoiceStatus status,
            PaymentMethod paymentMethod,
            Instant before);
}
