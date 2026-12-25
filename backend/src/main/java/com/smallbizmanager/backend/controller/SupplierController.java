package com.smallbizmanager.backend.controller;


import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.security.CustomUserDetails;

import com.smallbizmanager.backend.dto.request.CreateSupplierPaymentRequest;
import com.smallbizmanager.backend.dto.request.CreateSupplierRequest;
import com.smallbizmanager.backend.dto.request.PayOpeningBalanceRequest;
import com.smallbizmanager.backend.dto.request.UpdateSupplierRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.OpeningPaymentResponse;
import com.smallbizmanager.backend.dto.response.PurchaseOrderSummaryResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtDetailResponse;
import com.smallbizmanager.backend.dto.response.SupplierDebtSummaryResponse;
import com.smallbizmanager.backend.dto.response.SupplierPaymentDetailResponse;
import com.smallbizmanager.backend.dto.response.SupplierPaymentResponse;
import com.smallbizmanager.backend.dto.response.SupplierResponse;
import com.smallbizmanager.backend.enums.SupplierStatus;
import com.smallbizmanager.backend.service.SupplierService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequiredArgsConstructor  
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequestMapping("/api/suppliers")
@Validated 
public class SupplierController {

    SupplierService supplierService;

    // Nhân viên kho cần danh sách NCC để lập phiếu nhập; kế toán cần để đối chiếu công nợ.
    @GetMapping("")
    @PreAuthorize ("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
    public ApiResponse<Page<SupplierResponse>> getSuppliers(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(10) @Max(50) int size,
        @RequestParam(name = "search", required = false) String search,
        @RequestParam(name = "status", required = false) SupplierStatus status
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "code"));

        Page<SupplierResponse> data = supplierService.getSuppliers(search, status, pageable);

        return ApiResponse.<Page<SupplierResponse>>builder()
                        .code(200)
                        .message("Danh sách nhà cung cấp lấy thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("")
    @PreAuthorize ("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<SupplierResponse> createSupplier(
        @Valid @RequestBody CreateSupplierRequest request
    ){

        SupplierResponse data = supplierService.createSupplier(request);
        return ApiResponse.<SupplierResponse>builder()
                        .code(201)
                        .message("Tạo mới nhà cung cấp thành công")
                        .data(data)
                        .build();
    }

    @PutMapping("/{id}")
    @PreAuthorize ("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<SupplierResponse> updateSupplier(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateSupplierRequest request
    ){

        SupplierResponse data = supplierService.updateSupplier(id, request);
        return ApiResponse.<SupplierResponse>builder()
                        .code(200)
                        .message("Cập nhật nhà cung cấp thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/{id}/lock")
    @PreAuthorize ("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<Void> lockSupplier(@PathVariable(name = "id") Long id) {

        supplierService.lockSupplier(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Khóa nhà cung cấp thành công")
                        .data(null)
                        .build();
    }

    @PostMapping("/{id}/unlock")
    @PreAuthorize ("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<Void> unlockSupplier(@PathVariable(name = "id") Long id) {

        supplierService.unlockSupplier(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Mở khóa nhà cung cấp thành công")
                        .data(null)
                        .build();
    }

    @GetMapping("/{id}/purchase-orders")
    @PreAuthorize ("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
    public ApiResponse<Page<PurchaseOrderSummaryResponse>> getPurchaseOrders(
        @PathVariable(name = "id") Long id,
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));

        Page<PurchaseOrderSummaryResponse> data = supplierService.getPurchaseOrders(id, pageable);
        return ApiResponse.<Page<PurchaseOrderSummaryResponse>>builder()
                        .code(200)
                        .message("Lấy lịch sử phiếu nhập thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/{id}/payments")
    @PreAuthorize ("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<Page<SupplierPaymentResponse>> getPayments(
        @PathVariable(name = "id") Long id,
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));

        Page<SupplierPaymentResponse> data = supplierService.getPayments(id, pageable);
        return ApiResponse.<Page<SupplierPaymentResponse>>builder()
                        .code(200)
                        .message("Lấy lịch sử thanh toán thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/payments/{paymentId}")
    @PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<SupplierPaymentDetailResponse> getPaymentDetail(
        @PathVariable(name = "paymentId") Long paymentId
    ){
        SupplierPaymentDetailResponse data = supplierService.getSupplierPaymentDetail(paymentId);
        return ApiResponse.<SupplierPaymentDetailResponse>builder()
                        .code(200)
                        .message("Lấy chi tiết phiếu chi thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/payments")
    @PreAuthorize ("hasAnyRole('OWNER', 'ACCOUNTANT')")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<SupplierPaymentDetailResponse> createSupplierPayment(
        @Valid @RequestBody CreateSupplierPaymentRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        SupplierPaymentDetailResponse data = supplierService.createSupplierPayment(request, me.getUserId());
        return ApiResponse.<SupplierPaymentDetailResponse>builder()
                        .code(201)
                        .message("Trả tiền nhà cung cấp thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/debts")
    @PreAuthorize ("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<Page<SupplierDebtSummaryResponse>> getSuppliersWithDebt(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(50) int size,
        @RequestParam(name = "search", required = false) String search
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.ASC, "code"));

        Page<SupplierDebtSummaryResponse> data = supplierService.getSuppliersWithDebt(search, pageable);
        return ApiResponse.<Page<SupplierDebtSummaryResponse>>builder()
                        .code(200)
                        .message("Danh sách công nợ phải trả lấy thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/{id}/debts")
    @PreAuthorize ("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<SupplierDebtDetailResponse> getSupplierDebtDetail(
        @PathVariable(name = "id") Long id
    ){
        SupplierDebtDetailResponse data = supplierService.getSupplierDebtDetail(id);
        return ApiResponse.<SupplierDebtDetailResponse>builder()
                        .code(200)
                        .message("Chi tiết công nợ nhà cung cấp lấy thành công")
                        .data(data)
                        .build();
    }

    @PostMapping("/{id}/opening-payments")
    @PreAuthorize ("hasAnyRole('OWNER', 'ACCOUNTANT')")
    public ApiResponse<OpeningPaymentResponse> paidOpeningBalance(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody PayOpeningBalanceRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        return ApiResponse.<OpeningPaymentResponse>builder()
                        .code(200)
                        .message("Trả nợ đầu kỳ cho nhà cung cấp thành công")
                        .data(supplierService.paidOpeningBalance(id, request, me.getUserId()))
                        .build();
    }
}
