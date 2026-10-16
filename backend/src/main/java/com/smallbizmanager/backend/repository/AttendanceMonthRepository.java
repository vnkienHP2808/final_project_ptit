package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.AttendanceMonth;

public interface AttendanceMonthRepository extends JpaRepository<AttendanceMonth, String> {
}
