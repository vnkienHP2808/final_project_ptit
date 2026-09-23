package com.smallbizmanager.backend.dto.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.Setter;

@Builder
@Getter 
@Setter 
@AllArgsConstructor
public class ApiResponse<T>{
    int code;
    String message;
    T data;
}
