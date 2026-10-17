package com.smallbizmanager.backend.repository;

import java.util.Collection;
import java.util.List;
import java.util.Optional;

import jakarta.persistence.LockModeType;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.Employee;
import com.smallbizmanager.backend.enums.ContractType;

public interface EmployeeRepository extends JpaRepository<Employee, Long> {

    boolean existsByCode(String code);
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT e FROM Employee e WHERE e.id = :id")
    Optional<Employee> findByIdForUpdate(@Param("id") Long id);

    boolean existsByIdNumber(String idNumber);

    Optional<Employee> findByUserId(Long userId);

    Optional<Employee> findByIdAndIsDeletedFalse(Long employeeId);

    // gom cả lô mã NV rồi load 1 lần, tránh query từng dòng khi nhập công/lương
    List<Employee> findByCodeInAndIsDeletedFalse(Collection<String> codes);

    List<Employee> findByIsDeletedFalseOrderByCodeAsc();

    @Query(value = "SELECT MAX(CAST(SUBSTRING(code, 4) AS INTEGER)) FROM employees WHERE code ~ '^NV-[0-9]+$'", nativeQuery = true)
    Integer findMaxCodeNumber();

    boolean existsByIdNumberAndIsDeletedFalse(String idNumber);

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
