package com.smallbizmanager.backend.service.productimport;

import java.util.List;
import java.util.Set;

// Các dòng của file đã đọc, chưa nhận cột. text: csv/txt (mọi ô là chữ gõ tay).
public record ImportSheet(List<Line> lines, boolean text) {

    // number: số dòng như Excel hiển thị; numericColumns: vị trí các ô số thật của Excel (csv/txt thì rỗng)
    public record Line(int number, List<String> cells, Set<Integer> numericColumns) {
    }

    // ô của các dòng [from, to); vượt quá số dòng thì dừng ở dòng cuối
    public List<List<String>> cells(int from, int to) {
        int start = Math.min(Math.max(from, 0), lines.size());
        int end = Math.min(Math.max(to, start), lines.size());
        return lines.subList(start, end).stream().map(Line::cells).toList();
    }
}
