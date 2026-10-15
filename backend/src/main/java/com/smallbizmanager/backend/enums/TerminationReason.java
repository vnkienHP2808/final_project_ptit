package com.smallbizmanager.backend.enums;

// Lý do chấm dứt để chọn trợ cấp: thôi việc (Đ46) hay mất việc do cơ cấu (Đ47)
public enum TerminationReason {
    RESIGN,
    CONTRACT_EXPIRED,
    DISMISSED,
    RESTRUCTURE,
    MERGER
}
