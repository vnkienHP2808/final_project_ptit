package com.smallbizmanager.backend.dto.request;

import java.util.Map;

// Cột người dùng chọn ở bảng ghép cột (Đợt 2): headerIndex lấy từ bản xem trước trước đó, columns là tên trường
// (ProductImportField) -> chỉ số cột từ 0; null là "Không dùng".
public record ProductImportColumnChoice(Integer headerIndex, Map<String, Integer> columns) {
}
