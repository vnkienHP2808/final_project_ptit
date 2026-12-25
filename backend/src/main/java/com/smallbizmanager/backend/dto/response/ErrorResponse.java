package com.smallbizmanager.backend.dto.response;

import java.time.Instant;

import org.springframework.http.HttpStatus;

import com.fasterxml.jackson.annotation.JsonFormat;

public record ErrorResponse(
    String code,
    int status,
    String message,
    @JsonFormat(shape = JsonFormat.Shape.STRING)
    Instant timestamp
) {

    public ErrorResponse(String code, HttpStatus status, String message) {
        this(code, status.value(), message, Instant.now());
    }

}
