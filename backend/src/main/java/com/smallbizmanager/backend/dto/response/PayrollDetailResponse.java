package com.smallbizmanager.backend.dto.response;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

// Chi tiết 1 dòng lương kèm lịch sử sửa tay (ngoại lệ 17.1)
public record PayrollDetailResponse(
    PayrollRowResponse row,
    List<AdjustmentResponse> adjustments
) {
    public record AdjustmentResponse(
        Long id,
        String fieldName,
        BigDecimal oldValue,
        BigDecimal newValue,
        String reason,
        String createdBy,
        Instant createdAt
    ) {}
}
