package com.smallbizmanager.backend.dto.request;

import com.smallbizmanager.backend.enums.BankTransactionResolveAction;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record ResolveBankTransactionRequest(
    @NotNull(message = "Hành động xử lý không được để trống")
    BankTransactionResolveAction action,

    // bắt buộc khi action = ASSIGN_INVOICE
    Long invoiceId,

    // true = nv bán hàng chấp nhận gán dù số tiền lệch tổng hóa đơn (bắt buộc kèm note)
    Boolean acceptAmountMismatch,

    @Size(max = 500, message = "Ghi chú tối đa 500 ký tự")
    String note
) {

}