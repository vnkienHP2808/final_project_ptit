package com.smallbizmanager.backend.dto.response;

// Hộp thoại nhập sản phẩm hỏi trước khi chọn file: tắt đọc file bằng AI thì không ghi .md, .docx, PDF, ảnh là đọc được
public record ProductImportOptionsResponse(boolean aiEnabled) {
}
