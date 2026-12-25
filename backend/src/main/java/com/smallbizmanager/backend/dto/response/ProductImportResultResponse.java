package com.smallbizmanager.backend.dto.response;

import java.util.List;

public record ProductImportResultResponse(int createdCount, int skippedCount, List<ProductImportErrorRow> errors) {
}
