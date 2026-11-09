package com.smallbizmanager.backend.dto.response;

import java.time.LocalDate;
import java.util.List;

public record TaxPolicyResponse(
        Long id,
        String name,
        LocalDate effectiveFrom,
        LocalDate effectiveTo,
        String description,
        List<TaxBracketResponse> brackets
) {
}
