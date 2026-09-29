package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Customer;
import com.smallbizmanager.backend.enums.CustomerGroup;

public interface CustomerRepository extends JpaRepository<Customer, Long> {

    boolean existsByPhoneAndIsDeletedFalse(String phone);

    boolean existsByPhoneAndIdNot(String phone, Long id);    
    
    // tên/code/sđt/email + lọc theo nhóm khách hàng
    @Query(value = """
            SELECT c FROM Customer c
            WHERE c.isDeleted = false
              AND (:keyword IS NULL
                OR LOWER(c.name) LIKE :keyword
                OR LOWER(c.code) LIKE :keyword
                OR c.phone LIKE :keyword
                OR LOWER(c.email) LIKE :keyword)
              AND (:group IS NULL OR c.customerGroup = :group)
            """,
            countQuery = """
            SELECT COUNT(c) FROM Customer c
            WHERE c.isDeleted = false
              AND (:keyword IS NULL
                OR LOWER(c.name) LIKE :keyword
                OR LOWER(c.code) LIKE :keyword
                OR c.phone LIKE :keyword
                OR LOWER(c.email) LIKE :keyword)
              AND (:group IS NULL OR c.customerGroup = :group)
            """)
    Page<Customer> searchCustomers(
            @Param("keyword") String keyword,
            @Param("group") CustomerGroup group,
            Pageable pageable);

    // công nợ = sum phần còn lại các hóa đơn ĐÃ HOÀN THÀNH mà chưa trả hết.
    @Query(value = """
            SELECT customer_id, SUM(total_amount - paid_amount)
            FROM invoices
            WHERE customer_id IN :ids AND payment_status <> 'PAID' AND status = 'COMPLETED'
            GROUP BY customer_id
            """, nativeQuery = true)
    List<Object[]> findDebtsByCustomerIds(@Param("ids") List<Long> ids);

    @Query(value = "SELECT COUNT(*) FROM invoices WHERE customer_id = :id AND payment_status <> 'PAID' AND status = 'COMPLETED'", nativeQuery = true)
    long countUnpaidInvoicesByCustomerId(@Param("id") Long id);
}
