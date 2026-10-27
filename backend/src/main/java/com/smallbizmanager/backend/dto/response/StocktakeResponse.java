package com.smallbizmanager.backend.dto.response;

import java.time.LocalDate;

import com.smallbizmanager.backend.enums.StocktakeStatus;

public record StocktakeResponse(
    Long id,
    String code,
    String warehouseName,
    LocalDate stocktakeDate,
    StocktakeStatus status,
    String note,
    String rejectReason,
    String createdByName,
    String approvedByName
) {

}
