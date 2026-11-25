package com.smallbizmanager.backend.exception;

import org.springframework.http.HttpStatus;

/**
 * Gán tay giao dịch ngân hàng vào đơn nháp nhưng xác nhận đơn thất bại. Giao dịch ngân hàng đã chuyển sang
 * NEEDS_REFUND và phải được lưu, nên lỗi này không làm rollback giao dịch DB đang chạy (xem noRollbackFor).
 */
public class InvoiceConfirmFailedException extends AppException {

    public InvoiceConfirmFailedException(String reason) {
        super("INVOICE_CONFIRM_FAILED", "Không thể xác nhận hóa đơn: " + reason, HttpStatus.CONFLICT);
    }
}
