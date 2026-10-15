package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.RevenueRecord;

public interface RevenueRecordRepository extends JpaRepository<RevenueRecord, Long> {

    Optional<RevenueRecord> findByEmployeeIdAndWorkDate(Long employeeId, LocalDate workDate);

    List<RevenueRecord> findByEmployeeIdAndWorkDateBetweenOrderByWorkDateAsc(
            Long employeeId, LocalDate from, LocalDate to);

    // Tổng doanh số từng người trong kỳ để tính hoa hồng REVENUE
    @Query("""
            SELECT r.employee.id AS employeeId,
                    COALESCE(SUM(r.amount), 0) AS revenueTotal
              FROM RevenueRecord r
              WHERE r.workDate BETWEEN :from AND :to
              GROUP BY r.employee.id
              """)
    List<RevenueTotalRow> sumRevenueByPeriod(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    interface RevenueTotalRow {
        Long getEmployeeId();
        BigDecimal getRevenueTotal();
    }
}
