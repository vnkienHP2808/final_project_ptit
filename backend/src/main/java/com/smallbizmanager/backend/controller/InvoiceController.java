package com.smallbizmanager.backend.controller;

import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.CreateInvoiceRequest;
import com.smallbizmanager.backend.dto.request.InitTransferRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.InvoiceDetailResponse;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.InvoiceService;

import jakarta.validation.Valid;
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

    @PostMapping("/cash")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<InvoiceDetailResponse> createInvoiceCash(
        @Valid @RequestBody CreateInvoiceRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<InvoiceDetailResponse>builder()
                        .code(201)
                        .message("Tạo phiếu đơn hàng thành công")
                        .data(invoiceService.createInvoiceCash(request, me.getUserId()))
                        .build();
    }

    @PostMapping("/transfer/init")
    public ApiResponse<InvoiceDetailResponse> initInvoiceTransfer(
        @Valid @RequestBody InitTransferRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<InvoiceDetailResponse>builder()
                        .code(200)
                        .message("Tạo phiếu đơn hàng thành công")
                        .data(null)
                        .build();
    }

    @PostMapping("/transfer/{id}/confirm")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<InvoiceDetailResponse> confirmInvoiceTransfer(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<InvoiceDetailResponse>builder()
                        .code(201)
                        .message("Tạo phiếu đơn hàng thành công")
                        .data(null)
                        .build();
    }
}
