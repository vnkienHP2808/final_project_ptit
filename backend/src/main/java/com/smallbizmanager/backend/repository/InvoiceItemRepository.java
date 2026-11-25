package com.smallbizmanager.backend.repository;

import java.util.Collection;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.InvoiceItem;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;

public interface InvoiceItemRepository extends JpaRepository<InvoiceItem, Long> {

    List<InvoiceItem> findByInvoice_Id(Long invoiceId);

    // Tổng số lượng đã trả theo từng dòng hóa đơn gốc (chỉ tính phiếu RETURN đã hoàn thành).
    @Query("""
            SELECT ii.originalInvoiceItem.id, COALESCE(SUM(ii.quantity), 0)
            FROM InvoiceItem ii
            WHERE ii.originalInvoiceItem.id IN :itemIds
              AND ii.invoice.type = :returnType
              AND ii.invoice.status = :completed
            GROUP BY ii.originalInvoiceItem.id
            """)
    List<Object[]> findReturnedQuantities(
            @Param("itemIds") Collection<Long> itemIds,
            @Param("returnType") InvoiceType returnType,
            @Param("completed") InvoiceStatus completed);
}
