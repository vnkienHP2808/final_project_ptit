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

    // Tổng công + giờ tăng ca từng người trong tháng để tính lương.
    // Tách riêng dòng HOLIDAY để tính lương lễ hệ số riêng (BLLĐ Đ98);
    // giờ đêm (thường + OT đêm) tính phụ trội 30%/20% riêng.
    // Ngày STOPPAGE (ngừng việc Đ99) tính lương ngừng riêng nên loại khỏi công thường.
    @Query("""
            SELECT a.employee.id AS employeeId,
                    COALESCE(SUM(CASE WHEN a.status <> com.smallbizmanager.backend.enums.AttendanceStatus.HOLIDAY AND a.status <> com.smallbizmanager.backend.enums.AttendanceStatus.STOPPAGE THEN a.workAmount ELSE 0 END), 0) AS workDays,
                    COALESCE(SUM(CASE WHEN a.status <> com.smallbizmanager.backend.enums.AttendanceStatus.HOLIDAY AND a.status <> com.smallbizmanager.backend.enums.AttendanceStatus.STOPPAGE THEN a.otHours ELSE 0 END), 0) AS otHours,
                    COALESCE(SUM(CASE WHEN a.status = com.smallbizmanager.backend.enums.AttendanceStatus.HOLIDAY THEN a.workAmount ELSE 0 END), 0) AS holidayDays,
                    COALESCE(SUM(CASE WHEN a.status = com.smallbizmanager.backend.enums.AttendanceStatus.HOLIDAY THEN a.otHours ELSE 0 END), 0) AS holidayOtHours,
                    COALESCE(SUM(a.nightHours), 0) AS nightHours,
                    COALESCE(SUM(a.nightOtHours), 0) AS nightOtHours
             FROM Attendance a
             WHERE a.workDate BETWEEN :from AND :to
             GROUP BY a.employee.id
             """)
    List<MonthlyAttendanceRow> sumMonthly(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    // Ngày lễ nhân viên có đi làm (workAmount > 0) để trừ khỏi công lễ hưởng lương
    @Query("""
            SELECT a.employee.id AS employeeId, a.workDate AS workDate
             FROM Attendance a
             WHERE a.workDate BETWEEN :from AND :to
               AND a.status = com.smallbizmanager.backend.enums.AttendanceStatus.HOLIDAY
               AND a.workAmount > 0
             """)
    List<HolidayWorkRow> findHolidayWork(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    interface HolidayWorkRow {
        Long getEmployeeId();
        LocalDate getWorkDate();
    }

    // Công + OT ngày nghỉ hằng tuần (không phải lễ, không phải ngừng việc) của từng người
    // để tính hệ số cuối tuần riêng.
    // Ngày lễ trùng ngày nghỉ tuần do dòng HOLIDAY chi phối (hệ số lễ) nên query này loại sẵn.
    @Query("""
            SELECT a.employee.id AS employeeId,
                    COALESCE(SUM(a.workAmount), 0) AS weekendDays,
                    COALESCE(SUM(a.otHours), 0) AS weekendOtHours
             FROM Attendance a
             WHERE a.workDate IN :dates
               AND a.status <> com.smallbizmanager.backend.enums.AttendanceStatus.HOLIDAY
               AND a.status <> com.smallbizmanager.backend.enums.AttendanceStatus.STOPPAGE
             GROUP BY a.employee.id
             """)
    List<WeekendRow> sumWeekend(@Param("dates") List<LocalDate> dates);

    interface WeekendRow {
        Long getEmployeeId();
        BigDecimal getWeekendDays();
        BigDecimal getWeekendOtHours();
    }

    interface MonthlyAttendanceRow {
        Long getEmployeeId();
        BigDecimal getWorkDays();
        BigDecimal getOtHours();
        BigDecimal getHolidayDays();
        BigDecimal getHolidayOtHours();
        BigDecimal getNightHours();
        BigDecimal getNightOtHours();
    }

    // Tổng giờ tăng ca (mọi loại ngày) từng người trong khoảng ngày — kiểm tra trần 200 giờ/năm
    @Query("""
            SELECT a.employee.id AS employeeId,
                    COALESCE(SUM(a.otHours), 0) AS yearOtHours
             FROM Attendance a
             WHERE a.workDate BETWEEN :from AND :to
             GROUP BY a.employee.id
             """)
    List<YearOtRow> sumOtYearToDate(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    interface YearOtRow {
        Long getEmployeeId();
        BigDecimal getYearOtHours();
    }

    // Ngày nghỉ không hưởng lương ghi trên bảng công (LEAVE công 0, ABSENT):
    // cộng với đơn UNPAID để xét miễn đóng BH khi nghỉ KL từ 14 ngày làm việc
    @Query("""
            SELECT a.employee.id AS employeeId, a.workDate AS workDate
             FROM Attendance a
             WHERE a.workDate BETWEEN :from AND :to
               AND (a.status = com.smallbizmanager.backend.enums.AttendanceStatus.ABSENT
                 OR (a.status = com.smallbizmanager.backend.enums.AttendanceStatus.LEAVE
                   AND a.workAmount <= 0))
             """)
    List<UnpaidAttendanceRow> findUnpaidAttendanceDays(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);

    interface UnpaidAttendanceRow {
        Long getEmployeeId();
        LocalDate getWorkDate();
    }

    // Ngày ngừng việc (Đ99) từng người trong kỳ để tính lương ngừng riêng
    @Query("""
            SELECT a.employee.id AS employeeId, a.workDate AS workDate
             FROM Attendance a
             WHERE a.workDate BETWEEN :from AND :to
               AND a.status = com.smallbizmanager.backend.enums.AttendanceStatus.STOPPAGE
             """)
    List<UnpaidAttendanceRow> findStoppageDays(
            @Param("from") LocalDate from,
            @Param("to") LocalDate to);
}
