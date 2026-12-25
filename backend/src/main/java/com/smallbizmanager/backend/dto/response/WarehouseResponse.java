package com.smallbizmanager.backend.dto.response;

public record WarehouseResponse(
    Long id,
    String name,
    String address,
    Boolean isDefault
) {
}
