package com.smallbizmanager.backend.dto.response;

public record AttendanceAutoImportResponse(
        String filename,
        String month,
        int importedCount,
        int skippedCount,
        // IMPORTED: nhập hết; PARTIAL: nhập một phần; FAILED: không nhập được; SKIPPED: bỏ qua
        String status,
        String message) {
}
