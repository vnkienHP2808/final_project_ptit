package com.smallbizmanager.backend.repository;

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
}
