package com.smallbizmanager.backend.dto;

public record SendMailEvent(
    String to,
    String subject,
    String content
) {

}
