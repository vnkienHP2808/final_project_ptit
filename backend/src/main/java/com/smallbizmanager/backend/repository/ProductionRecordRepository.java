package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.ProductionRecord;

public interface ProductionRecordRepository extends JpaRepository<ProductionRecord, Long> {

    Optional<ProductionRecord> findByEmployeeIdAndWorkDateAndItemCode(
            Long employeeId, LocalDate workDate, String itemCode);

    List<ProductionRecord> findByEmployeeIdAndWorkDateBetweenOrderByWorkDateAscItemCodeAsc(
            Long employeeId, LocalDate from, LocalDate to);

    void deleteByEmployeeIdAndWorkDateAndItemCode(Long employeeId, LocalDate workDate, String itemCode);

    // Tổng tiền sản phẩm + số ngày có sản lượng từng người trong kỳ để tính lương PIECE
    @Query("""
            SELECT r.employee.id AS employeeId,
                    COALESCE(SUM(r.quantity * r.unitPrice), 0) AS pieceTotal,
                    COUNT(DISTINCT r.workDate) AS pieceDays
             FROM ProductionRecord r
             WHERE r.workDate BETWEEN :from AND :to
             GROUP BY r.employee.id
             """)
    List<PieceTotalRow> sumPieceByPeriod(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    interface PieceTotalRow {
        Long getEmployeeId();
        BigDecimal getPieceTotal();
        Long getPieceDays();
    }
}
