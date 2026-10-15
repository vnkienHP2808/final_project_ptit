package com.smallbizmanager.backend.dto.response;

public record ProductImageResponse(
    Long id,
    String fileName,
    String url,
    Boolean isPrimary,
    Long fileSize
) {

}
