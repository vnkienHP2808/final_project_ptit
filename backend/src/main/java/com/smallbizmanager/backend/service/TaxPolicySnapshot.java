package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.List;

// Bản snapshot biểu thuế tại một ngày, dùng cho PayrollService trong suốt một lần tính bảng lương.
public record TaxPolicySnapshot(
        Long id,
        String name,
        LocalDate effectiveFrom,
        LocalDate effectiveTo,
        List<Bracket> brackets
) {

    public TaxPolicySnapshot {
        brackets = brackets == null
                ? List.of()
                : brackets.stream()
                        .sorted(Comparator.comparing(Bracket::lowerBound))
                        .toList();
    }

    public boolean hasBrackets() {
        return !brackets.isEmpty();
    }

    public record Bracket(
            int bracketOrder,
            BigDecimal lowerBound,
            BigDecimal upperBound,
            BigDecimal rate
    ) {
    }
}
