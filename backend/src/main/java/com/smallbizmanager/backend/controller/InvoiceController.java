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
import com.smallbizmanager.backend.dto.response.InitTransferResponse;
import com.smallbizmanager.backend.dto.response.InvoiceDetailResponse;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.InvoiceService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequestMapping("/api/invoices")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated 
@PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF')")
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
    public ApiResponse<InitTransferResponse> initInvoiceTransfer(
        @Valid @RequestBody InitTransferRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        
        InitTransferResponse data = invoiceService.initInvoiceTransfer(request, me.getUserId());
        return ApiResponse.<InitTransferResponse>builder()
                        .code(200)
                        .message("Lưu hóa đơn nháp và tạo QR thanh toán thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/transfer/{id}/confirm")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<InvoiceDetailResponse> confirmInvoiceTransfer(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        InvoiceDetailResponse data = invoiceService.confirmInvoiceTransfer(id, me.getUserId());
        return ApiResponse.<InvoiceDetailResponse>builder()
                        .code(201)
                        .message("Tạo phiếu đơn hàng thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/transfer/{id}/cancel")
    public ApiResponse<Void> cancelInvoiceTransfer(
        @PathVariable(name = "id") Long id
    ){
        invoiceService.cancelInvoiceTransfer(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Hủy đơn thành công")
                        .data(null)
                        .build();
    }
}
