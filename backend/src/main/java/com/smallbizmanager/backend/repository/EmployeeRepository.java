package com.smallbizmanager.backend.repository;

import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.ContractType;

public interface EmployeeRepository extends JpaRepository<Employee, Long> {

    boolean existsByCode(String code);

    boolean existsByIdNumber(String idNumber);

    Optional<Employee> findByUserId(Long userId);

    Optional<Employee> findByIdAndIsDeletedFalse(Long employeeId);

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 4) AS INTEGER)) FROM employees WHERE code ~ '^NV-[0-9]+$'", nativeQuery = true)
    Integer findMaxCodeNumber();

    boolean existsByIdNumberAndIsDeletedFalse(String idNumber);

    // Tổng lương cơ bản của nhân viên đang làm việc trong tháng:
    // chưa nghỉ việc/xóa, vào làm trước/ngày cuối tháng, chưa nghỉ (hoặc nghỉ sau/ngày đầu tháng)
    @Query(value = """
            SELECT COALESCE(SUM(e.base_salary), 0)
            FROM employees e
            WHERE e.is_deleted = FALSE
              AND e.start_date <= :lastDay
              AND (e.end_date IS NULL OR e.end_date >= :firstDay)
            """, nativeQuery = true)
    java.math.BigDecimal sumActiveBaseSalary(
            @Param("firstDay") java.time.LocalDate firstDay,
            @Param("lastDay") java.time.LocalDate lastDay);

    @Query(value = """
            SELECT COUNT(*)
            FROM employees e
            WHERE e.is_deleted = FALSE
              AND e.start_date <= :lastDay
              AND (e.end_date IS NULL OR e.end_date >= :firstDay)
            """, nativeQuery = true)
    long countActive(
            @Param("firstDay") java.time.LocalDate firstDay,
            @Param("lastDay") java.time.LocalDate lastDay);

    @Query(value = """
            SELECT e FROM Employee e
            WHERE e.isDeleted = false
              AND (:keyword IS NULL
                OR LOWER(e.code) LIKE :keyword
                OR LOWER(e.fullName) LIKE :keyword
                OR e.phone LIKE :keyword
                OR LOWER(e.email) LIKE :keyword
                OR e.idNumber LIKE :keyword)
              AND (:department IS NULL OR e.department = :department)
              AND (:contractType IS NULL OR e.contractType = :contractType)
              AND (:workingOnly IS NULL OR (:workingOnly = true AND e.endDate IS NULL)
                   OR (:workingOnly = false AND e.endDate IS NOT NULL))
            """,
            countQuery = """
            SELECT COUNT(e) FROM Employee e
            WHERE e.isDeleted = false
              AND (:keyword IS NULL
                OR LOWER(e.code) LIKE :keyword
                OR LOWER(e.fullName) LIKE :keyword
                OR e.phone LIKE :keyword
                OR LOWER(e.email) LIKE :keyword
                OR e.idNumber LIKE :keyword)
              AND (:department IS NULL OR e.department = :department)
              AND (:contractType IS NULL OR e.contractType = :contractType)
              AND (:workingOnly IS NULL OR (:workingOnly = true AND e.endDate IS NULL)
                   OR (:workingOnly = false AND e.endDate IS NOT NULL))
            """)
    Page<Employee> searchEmployees(
            @Param("keyword") String keyword,
            @Param("department") String department,
            @Param("contractType") ContractType contractType,
            @Param("workingOnly") Boolean workingOnly,
            Pageable pageable);
}
