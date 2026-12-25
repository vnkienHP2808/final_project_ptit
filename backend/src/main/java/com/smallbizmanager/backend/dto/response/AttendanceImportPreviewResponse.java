package com.smallbizmanager.backend.dto.response;

import java.util.List;

import com.smallbizmanager.backend.dto.request.AttendanceUpsertItem;

public record AttendanceImportPreviewResponse(
        List<AttendanceUpsertItem> validRows,
        List<AttendanceImportErrorRow> errorRows,
        int validCount,
        int errorCount) {
}
