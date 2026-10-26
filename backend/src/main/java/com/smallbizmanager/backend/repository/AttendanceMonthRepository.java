package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.AttendanceMonth;

public interface AttendanceMonthRepository extends JpaRepository<AttendanceMonth, String> {

    // Tự tạo dòng ngày công chuẩn nếu tháng chưa có, không ghi đè giá trị sửa tay.
    // Dùng native INSERT ... ON CONFLICT để an toàn khi 2 request đọc cùng lúc.
    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query(value = """
            INSERT INTO attendance_months (period, standard_days)
            VALUES (:period, :standardDays)
            ON CONFLICT (period) DO NOTHING
            """, nativeQuery = true)
    int insertIfAbsent(@Param("period") String period, @Param("standardDays") int standardDays);
}
