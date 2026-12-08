package com.smallbizmanager.backend.dto.response;

import java.util.List;
import java.util.Map;

// Bảng ghép cột (Đợt 2): chỉ có khi AI ghép hoặc người dùng đã chọn cột. headerIndex gửi lại nguyên khi xem trước lại;
// headerRowNumber là số dòng như Excel hiển thị; headers là chữ ở dòng tiêu đề theo vị trí cột; columns là trường -> cột
// (từ 0); missing là nhãn các trường bắt buộc chưa có cột; fields là các trường để FE vẽ danh sách chọn.
public record ProductImportColumnsView(
        String source,
        int headerIndex,
        int headerRowNumber,
        List<String> headers,
        Map<String, Integer> columns,
        List<String> missing,
        List<FieldView> fields) {

    public record FieldView(String key, String label, boolean required) {
    }
}
