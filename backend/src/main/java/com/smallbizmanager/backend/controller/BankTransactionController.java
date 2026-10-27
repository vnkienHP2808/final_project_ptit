package com.smallbizmanager.backend.controller;

import java.time.LocalDate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.smallbizmanager.backend.dto.request.ResolveBankTransactionRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.BankTransactionDetail;
import com.smallbizmanager.backend.dto.response.BankTransactionSummary;
import com.smallbizmanager.backend.enums.BankTransactionStatus;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.BankTransactionService;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/bank-transactions")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER', 'ACCOUNTANT')")
public class BankTransactionController {

    BankTransactionService bankTransactionService;

    @GetMapping("")
    public ApiResponse<Page<BankTransactionSummary>> getBankTransactionHistory(
        @RequestParam(name = "page", required = false, defaultValue = "0") @Min(0) int page,
        @RequestParam(name = "size", required = false, defaultValue = "10") @Min(1) @Max(50) int size,
        @RequestParam(name = "status", required = false) BankTransactionStatus status,
        @RequestParam(name = "date", required = false) LocalDate date
    ){
        Pageable pageable = PageRequest.of(page, size, Sort.by(Sort.Direction.DESC, "bankTime"));

        Page<BankTransactionSummary> data = bankTransactionService.getBankTransactionHistory(status, date, pageable);

        return ApiResponse.<Page<BankTransactionSummary>>builder()
                    .code(200)
                    .message("Lấy danh sách giao dịch ngân hàng thành công")
                    .data(data)
                    .build();
    }

    @GetMapping("/{id}")
    public ApiResponse<BankTransactionDetail> getBankTransactionDetail(
        @PathVariable(name = "id") Long id
    ){
        return ApiResponse.<BankTransactionDetail>builder()
                    .code(200)
                    .message("Lấy chi tiết giao dịch ngân hàng thành công")
                    .data(bankTransactionService.getBankTransactionDetail(id))
                    .build();
    }

    @PostMapping("/{id}/resolve")
    public ApiResponse<Void> resolveBankTransaction(
        @PathVariable(name = "id") Long id,
        @RequestBody @Valid ResolveBankTransactionRequest request,
        @AuthenticationPrincipal CustomUserDetails me
    ){
        bankTransactionService.resolveBankTransaction(id, request, me.getUserId());

        return ApiResponse.<Void>builder()
                    .code(200)
                    .message("Xử lý giao dịch ngân hàng thành công")
                    .build();
    }
}