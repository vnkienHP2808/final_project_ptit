package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.AttendanceMonth;

// Query khóa chấm công đọc bảng lương — nhánh UC17 chưa có entity/repository cho
// bảng payrolls (UC19 sẽ bổ sung PayrollRepository) nên tạm mượn domain type
// AttendanceMonth (id chính là period dạng yyyy-MM). Native query không đọc bảng
// attendance_months. Contract với UC19: status khóa là APPROVED/PAID.
public interface PayrollLockRepository extends JpaRepository<AttendanceMonth, String> {

    @Query(value = "SELECT COUNT(*) > 0 FROM payrolls WHERE period = :period AND status IN ('APPROVED', 'PAID')", nativeQuery = true)
    boolean existsLockedPayroll(@Param("period") String period);
}
