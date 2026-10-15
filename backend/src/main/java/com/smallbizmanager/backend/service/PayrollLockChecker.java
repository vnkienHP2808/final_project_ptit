package com.smallbizmanager.backend.service;

import java.util.List;

import org.springframework.stereotype.Component;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import lombok.AccessLevel;
import lombok.experimental.FieldDefaults;

// Khóa chấm công suy từ bảng lương (thay cho bảng attendance_periods đã bỏ):
// tháng nào đã có dòng lương APPROVED/PAID thì không được sửa công nữa.
@Component
@FieldDefaults(level = AccessLevel.PRIVATE)
public class PayrollLockChecker {

    @PersistenceContext
    EntityManager entityManager;

    public boolean isLocked(String period) {
        List<?> rows = entityManager.createNativeQuery(
                "SELECT 1 FROM payrolls WHERE period = :period AND status IN ('APPROVED', 'PAID') LIMIT 1")
                .setParameter("period", period)
                .getResultList();
        return !rows.isEmpty();
    }
}
