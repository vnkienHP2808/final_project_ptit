package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Attendance;

public interface AttendanceRepository extends JpaRepository<Attendance, Long> {

    Optional<Attendance> findByEmployeeIdAndWorkDate(Long employeeId, LocalDate workDate);

    List<Attendance> findByWorkDateBetween(LocalDate start, LocalDate end);

    // Tổng công + giờ tăng ca từng người trong tháng để tính lương
    @Query("""
            SELECT a.employee.id AS employeeId,
                   COALESCE(SUM(a.workAmount), 0) AS workDays,
                   COALESCE(SUM(a.otHours), 0) AS otHours
            FROM Attendance a
            WHERE a.workDate BETWEEN :from AND :to
            GROUP BY a.employee.id
            """)
    List<MonthlyAttendanceRow> sumMonthly(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    interface MonthlyAttendanceRow {
        Long getEmployeeId();
        BigDecimal getWorkDays();
        BigDecimal getOtHours();
    }
}
