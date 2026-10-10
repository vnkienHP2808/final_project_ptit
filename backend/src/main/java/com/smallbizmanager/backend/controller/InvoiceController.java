package com.smallbizmanager.backend.controller;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.service.InvoiceService;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequestMapping("/api/invoice-orders")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated 
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
public class InvoiceController {

    InvoiceService invoiceService;

    @PostMapping("")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<Void> createInvoice(){

        return ApiResponse.<Void>builder()
                        .code(201)
                        .message("Tạo phiếu đơn hàng thành công")
                        .data(null)
                        .build();
    }
}
