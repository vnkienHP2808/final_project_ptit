package com.smallbizmanager.backend.dto.response;

public record SalaryTemplateResponse(
    Long id,
    String name,
    String department,
    boolean active,
    String note,
    int itemCount
) {
}
