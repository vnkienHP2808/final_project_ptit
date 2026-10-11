package com.smallbizmanager.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Customer;
import com.smallbizmanager.backend.enums.CustomerGroup;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.PaymentStatus;

public interface CustomerRepository extends JpaRepository<Customer, Long> {

    boolean existsByPhoneAndIsDeletedFalse(String phone);

    boolean existsByPhoneAndIdNot(String phone, Long id);

    boolean existsByCode(String code);

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 4) AS INTEGER)) FROM customers WHERE code ~ '^KH-[0-9]+$'", nativeQuery = true)
    Integer findMaxCodeNumber();    
    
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

    // công nợ = SUM phần còn lại các hóa đơn ĐÃ HOÀN THÀNH mà chưa trả hết.
    @Query("""
            SELECT i.customer.id, SUM(i.totalAmount - i.paidAmount)
            FROM Invoice i
            WHERE i.customer.id IN :ids
              AND i.paymentStatus <> :paid
              AND i.status = :completed
            GROUP BY i.customer.id
            """)
    List<Object[]> findDebtsByCustomerIds(
            @Param("ids") List<Long> ids,
            @Param("paid") PaymentStatus paid,
            @Param("completed") InvoiceStatus completed);

    @Modifying
    @Query("UPDATE Customer c SET c.point = c.point + :earned WHERE c.id = :id")
    int addPoints(@Param("id") Long id, @Param("earned") Integer earned);

    @Query(value = """
        SELECT c FROM Customer c
        WHERE (:keyword IS NULL OR c.phone LIKE :keyword) 
        AND c.isDeleted = FALSE
        """)
    Optional<Customer> findByKeyword(@Param("keyword") String keyword);
}
