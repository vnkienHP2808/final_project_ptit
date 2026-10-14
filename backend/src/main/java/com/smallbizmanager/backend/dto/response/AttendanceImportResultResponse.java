package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record AttendanceImportResultResponse(
        int importedCount,
        int skippedCount,
        List<AttendanceImportErrorRow> errors) {
}
