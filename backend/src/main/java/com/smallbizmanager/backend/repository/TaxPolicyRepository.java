package com.smallbizmanager.backend.repository;

import java.time.LocalDate;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.TaxPolicy;

public interface TaxPolicyRepository extends JpaRepository<TaxPolicy, Long> {

    // Lấy policy đang hiệu lực tại ngày tính lương, kèm sẵn các bậc thuế.
    // Dữ liệu chuẩn chỉ có tối đa 1 policy hiệu lực; nếu có chồng lấn thì bản mới nhất thắng.
    @Query("""
            SELECT DISTINCT p FROM TaxPolicy p
            LEFT JOIN FETCH p.brackets
            WHERE p.effectiveFrom <= :date
              AND (p.effectiveTo IS NULL OR p.effectiveTo >= :date)
            ORDER BY p.effectiveFrom DESC, p.id DESC
            """)
    List<TaxPolicy> findEffectiveAt(@Param("date") LocalDate date);

    @Query("""
            SELECT DISTINCT p FROM TaxPolicy p
            LEFT JOIN FETCH p.brackets
            ORDER BY p.effectiveFrom DESC, p.id DESC
            """)
    List<TaxPolicy> findAllWithBrackets();

    List<TaxPolicy> findAllByOrderByEffectiveFromDesc();
}
