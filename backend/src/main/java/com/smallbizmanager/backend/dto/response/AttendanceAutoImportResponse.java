package com.smallbizmanager.backend.dto.response;

public record AttendanceAutoImportResponse(
        String filename,
        String month,
        int importedCount,
        int skippedCount,
        // IMPORTED: vô hết; PARTIAL: rớt vài dòng; FAILED: khỏi nhập; SKIPPED: bỏ qua
        String status,
        String message) {
}
