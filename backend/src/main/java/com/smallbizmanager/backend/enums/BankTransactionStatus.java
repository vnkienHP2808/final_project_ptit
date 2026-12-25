package com.smallbizmanager.backend.enums;

public enum BankTransactionStatus {
    // Chưa đối soát được (sai/không có mã đơn) — chờ kế toán gán tay
    UNMATCHED,
    // Đã khớp và auto-confirm đơn thành công
    MATCHED,
    // Khớp đơn nhưng lệch số tiền — giữ đơn, chờ thu ngân xử lý
    AMOUNT_MISMATCH,
    // Tiền về sau khi đơn đã hủy/hết hạn — cần hoàn hoặc tạo đơn mới
    NEEDS_REFUND,

    REFUNDED
}
