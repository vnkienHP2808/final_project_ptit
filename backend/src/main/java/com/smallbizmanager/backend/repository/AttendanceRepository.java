package com.smallbizmanager.backend.repository;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.Attendance;

public interface AttendanceRepository extends JpaRepository<Attendance, Long> {

    Optional<Attendance> findByEmployeeIdAndWorkDate(Long employeeId, LocalDate workDate);

    // kèm employee trong cùng 1 query, tránh N+1 khi dựng bảng công/bảng lương
    @EntityGraph(attributePaths = "employee")
    List<Attendance> findByWorkDateBetween(LocalDate start, LocalDate end);
}
