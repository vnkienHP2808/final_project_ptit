package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Invoice;

public interface InvoiceRepository extends JpaRepository<Invoice, Long>{

    List<Invoice> findAllByCustomer_IdOrderByCreatedAtDesc(Long customerId);

    @Query(value = """
            SELECT invoice_id, COUNT(*) FROM invoice_items
            WHERE invoice_id IN :ids
            GROUP BY invoice_id""", nativeQuery = true)
    List<Object[]> findCountItemsByInvoiceIds(@Param("ids") List<Long> ids);
}
