package com.smallbizmanager.backend.dto.response;

import org.springframework.http.HttpStatus;

public record ErrorResponse(
    String code,
    HttpStatus status,
    String message
) {

}
