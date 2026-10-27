package com.smallbizmanager.backend.controller;


import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.CreateStocktakeRequest;
import com.smallbizmanager.backend.dto.request.RejectStocktakeRequest;
import com.smallbizmanager.backend.dto.request.UpdateStocktakeItemsRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.StocktakeDetailResponse;
import com.smallbizmanager.backend.dto.response.StocktakeResponse;
import com.smallbizmanager.backend.enums.StocktakeStatus;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.StocktakeService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController 
@RequestMapping("/api/stocktakes")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor 
@Validated 
@PreAuthorize("hasAnyRole('OWNER', 'WAREHOUSE_STAFF')")
public class StocktakeController {

    StocktakeService stocktakeService;

    @GetMapping("")
    public ApiResponse<Page<StocktakeResponse>> getStocktakes(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(50) int size,
        @RequestParam(name = "warehouseId", required = false) Long warehouseId,
        @RequestParam(name = "status", required = false) StocktakeStatus status
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt"));
        
        Page<StocktakeResponse> data = stocktakeService.getStocktakes(warehouseId, status, pageable);

        return ApiResponse.<Page<StocktakeResponse>>builder()
                            .code(200)
                            .message("Lấy danh sách phiếu kiểm kê thành công")
                            .data(data)
                            .build();
    }

    @PostMapping("")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiResponse<StocktakeDetailResponse> createStocktake(
        @Valid @RequestBody CreateStocktakeRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        StocktakeDetailResponse data = stocktakeService.createStocktake(request, me.getUserId());
        return ApiResponse.<StocktakeDetailResponse>builder()
                        .code(201)
                        .message("Tạo phiếu kiểm kê thành công")
                        .data(data)
                        .build();
    }

    @GetMapping("/{id}")
    public ApiResponse<StocktakeDetailResponse> getStocktakeDetail(
            @PathVariable(name = "id") Long id,
            @RequestParam(name = "categoryId", required = false) Long categoryId) {

        StocktakeDetailResponse data = stocktakeService.getStocktakeDetail(id, categoryId);
        return ApiResponse.<StocktakeDetailResponse>builder()
                        .code(200)
                        .message("Lấy chi tiết phiếu kiểm kê thành công")
                        .data(data)
                        .build();
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> deleteStocktake(@PathVariable(name = "id") Long id) {
        stocktakeService.deleteStocktake(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Xóa phiếu kiểm kê thành công")
                        .data(null)
                        .build();
    }

    @PutMapping("/{id}/items")
    public ApiResponse<StocktakeDetailResponse> updateStocktakeItem(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody UpdateStocktakeItemsRequest request
    ){

        return ApiResponse.<StocktakeDetailResponse>builder()
                        .code(200)
                        .message("Cập nhật số lượng thực tế thành công")
                        .data(stocktakeService.updateStocktakeItem(id, request))
                        .build();
    }

    @PutMapping("/{id}/submit")
    public ApiResponse<Void> submitStocktake(
        @PathVariable(name = "id") Long id
    ){

        stocktakeService.submitStocktake(id);
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Đã gửi đơn kiểm kê thành công")
                        .data(null)
                        .build();
    }

    @PutMapping("/{id}/approve")
    public ApiResponse<Void> approveStocktake(
        @PathVariable(name = "id") Long id,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        stocktakeService.approveStocktake(id, me.getUserId());
        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Chấp nhận phiếu kiểm kê thành công")
                        .data(null)
                        .build();
    }

    @PutMapping("/{id}/reject")
    public ApiResponse<Void> rejectStocktake(
        @PathVariable(name = "id") Long id,
        @Valid @RequestBody RejectStocktakeRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){

        stocktakeService.rejectStocktake(id, request, me.getUserId());

        return ApiResponse.<Void>builder()
                        .code(200)
                        .message("Từ chối phiếu kiểm kê thành công")
                        .data(null)
                        .build();
    }

}
