package com.smallbizmanager.backend.controller;

import java.time.LocalDate;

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
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.ImportProductRequest;
import com.smallbizmanager.backend.dto.request.UpdatePurchaseOrderRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.PurchaseOrderDetailResponse;
import com.smallbizmanager.backend.dto.response.PurchaseOrderListResponse;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.PurchaseOrderService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import org.springframework.web.bind.annotation.PutMapping;

@RestController 
@RequestMapping("/api/purchase-orders")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated 
public class PurchaseOrderController {

    PurchaseOrderService purchaseOrderService;

    @PostMapping("/import")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<PurchaseOrderDetailResponse> importProductFromSupplier(
        @Valid @RequestBody ImportProductRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        PurchaseOrderDetailResponse data =
                purchaseOrderService.importProductFromSupplier(request, me.getUserId());
        return ApiResponse.<PurchaseOrderDetailResponse>builder()
                        .code(201)
                        .message("Tạo phiếu nhập hàng thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
    public ApiResponse<Page<PurchaseOrderListResponse>> getListPurchaseOrder(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(100) int size,
        @RequestParam(name = "supplierId", required = false) Long supplierId,
        @RequestParam(name = "date", required = false) LocalDate date

    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));

        return  ApiResponse.<Page<PurchaseOrderListResponse>>builder()
                            .code(200)
                            .message("Lấy danh sách phiếu nhập hàng thành công")
                            .data(purchaseOrderService.getListPurchaseOrder(pageable, supplierId, date))
                            .build();
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF', 'ACCOUNTANT')")
    public ApiResponse<PurchaseOrderDetailResponse> getDetailPurchaseOrder(@PathVariable(name = "id") Long id){

        PurchaseOrderDetailResponse data = purchaseOrderService.getDetailPurchaseOrder(id);
        return ApiResponse.<PurchaseOrderDetailResponse>builder()
                        .code(200)
                        .message("Lấy chi tiết phiếu nhập hàng thành công")
                        .data(data)
                        .build();
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<PurchaseOrderDetailResponse> updatePurchaseOrder(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdatePurchaseOrderRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        PurchaseOrderDetailResponse data = purchaseOrderService.updatePurchaseOrder(id, request, me.getUserId());
        return ApiResponse.<PurchaseOrderDetailResponse>builder()
                        .code(200)
                        .message("Cập nhật phiếu nhập thành công")
                        .data(data)
                        .build();
    }

    @PutMapping("/{id}/complete")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<PurchaseOrderDetailResponse> completePurchaseOrder(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        PurchaseOrderDetailResponse data = purchaseOrderService.completePurchaseOrder(id, me.getUserId());
        return ApiResponse.<PurchaseOrderDetailResponse>builder()
                        .code(200)
                        .message("Chốt phiếu nhập thành công")
                        .data(data)
                        .build();
    }

    @PutMapping("/{id}/cancel")
    @PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
    public ApiResponse<PurchaseOrderDetailResponse> cancelPurchaseOrder(
        @PathVariable(name = "id") Long id
    ){
        PurchaseOrderDetailResponse data = purchaseOrderService.cancelPurchaseOrder(id);
        return ApiResponse.<PurchaseOrderDetailResponse>builder()
                        .code(200)
                        .message("Hủy phiếu nhập thành công")
                        .data(data)
                        .build();
    }
}
