package com.smallbizmanager.backend.controller;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.List;

import com.smallbizmanager.backend.dto.request.CreateInvoiceRequest;
import com.smallbizmanager.backend.dto.request.CreateInvoiceReturnRequest;
import com.smallbizmanager.backend.dto.request.InitTransferRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.InitTransferResponse;
import com.smallbizmanager.backend.dto.response.InvoiceDetailResponse;
import com.smallbizmanager.backend.dto.response.InvoiceSummaryResponse;
import com.smallbizmanager.backend.dto.response.ReturnableInvoiceResponse;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;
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

    @GetMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF', 'ACCOUNTANT')")
    public ApiResponse<Page<InvoiceSummaryResponse>> getInvoices(
        @RequestParam(name = "from", required = false) Instant from,
        @RequestParam(name = "to", required = false) Instant to,
        @RequestParam(name = "customerId", required = false) Long customerId,
        @RequestParam(name = "paymentMethod", required = false) PaymentMethod paymentMethod,
        @RequestParam(name = "type", required = false) InvoiceType type,
        Pageable pageable
    ){
        Page<InvoiceSummaryResponse> data = invoiceService.getInvoices(from, to, customerId, paymentMethod, type, pageable);
        return ApiResponse.<Page<InvoiceSummaryResponse>>builder()
                        .code(200)
                        .message("Lấy danh sách hóa đơn thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF', 'ACCOUNTANT')")
    public ApiResponse<InvoiceDetailResponse> getInvoiceById(
        @PathVariable(name = "id") Long id
    ){
        InvoiceDetailResponse data = invoiceService.getInvoiceById(id);
        return ApiResponse.<InvoiceDetailResponse>builder()
                        .code(200)
                        .message("Lấy chi tiết hóa đơn thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/returns")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<InvoiceDetailResponse> createInvoiceReturn(
        @Valid @RequestBody CreateInvoiceReturnRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<InvoiceDetailResponse>builder()
                        .code(201)
                        .message("Tạo phiếu trả hàng thành công")
                        .data(invoiceService.createInvoiceReturn(request, me.getUserId()))
                        .build();
    }

    @GetMapping("/{id}/returnable")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF', 'ACCOUNTANT')")
    public ApiResponse<ReturnableInvoiceResponse> getReturnableInvoice(
        @PathVariable(name = "id") Long id
    ){

        return ApiResponse.<ReturnableInvoiceResponse>builder()
                        .code(200)
                        .message("Lấy thông tin trả hàng thành công")
                        .data(invoiceService.getReturnableInvoice(id))
                        .build();
    }

    @GetMapping("/{id}/returns")
    @PreAuthorize("hasAnyRole('OWNER', 'SALES_STAFF', 'ACCOUNTANT')")
    public ApiResponse<List<InvoiceSummaryResponse>> getReturnsOfInvoice(
        @PathVariable(name = "id") Long id
    ){
        List<InvoiceSummaryResponse> data = invoiceService.getReturnsOfInvoice(id);
        return ApiResponse.<List<InvoiceSummaryResponse>>builder()
                        .code(200)
                        .message("Lấy lịch sử trả hàng thành công")
                        .data(data)
                        .build();
    }
}
