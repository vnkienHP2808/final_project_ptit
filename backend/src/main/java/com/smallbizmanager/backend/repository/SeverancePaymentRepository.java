package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.SeverancePayment;

public interface SeverancePaymentRepository extends JpaRepository<SeverancePayment, Long> {

    List<SeverancePayment> findByEmployeeIdOrderByPaidDateAscIdAsc(Long employeeId);

    // Tổng số tháng đã được tính trợ cấp của nhân viên (để trừ lần tính sau)
    @Query("""
            SELECT COALESCE(SUM(p.coveredMonths), 0) FROM SeverancePayment p
            WHERE p.employee.id = :employeeId
            """)
    long sumCoveredMonths(@Param("employeeId") Long employeeId);
}
