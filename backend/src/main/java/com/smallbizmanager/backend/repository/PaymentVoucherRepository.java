package com.smallbizmanager.backend.repository;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.PaymentVoucher;

public interface PaymentVoucherRepository extends JpaRepository<PaymentVoucher, Long> {

    List<PaymentVoucher> findByPeriodOrderByPaidDateAscIdAsc(String period);

    // Tổng đã chi trong kỳ để trừ công nợ 334
    @Query("""
            SELECT COALESCE(SUM(v.amount), 0) FROM PaymentVoucher v
            WHERE v.period = :period
            """)
    BigDecimal sumPaidByPeriod(@Param("period") String period);
}
