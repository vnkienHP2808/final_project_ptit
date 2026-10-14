package com.smallbizmanager.backend.util;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.DateUtil;
import org.apache.poi.ss.usermodel.Row;
import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.exception.AppException;

// Đọc ô Excel/CSV/TXT khi nhập file: trả null nếu ô trống, ném AppException
// kèm số dòng nếu sai định dạng để bên gọi gom lỗi theo dòng
public final class ImportFileUtil {

    private ImportFileUtil() {
    }

    public static String cellString(Cell cell) {
        if (cell == null || cell.getCellType() == CellType.BLANK) {
            return "";
        }
        if (cell.getCellType() == CellType.NUMERIC) {
            if (DateUtil.isCellDateFormatted(cell)) {
                return cell.getLocalDateTimeCellValue().toLocalDate().toString();
            }
            double d = cell.getNumericCellValue();
            return d == Math.floor(d) ? String.valueOf((long) d) : String.valueOf(d);
        }
        return cell.toString().trim();
    }

    public static BigDecimal cellDecimal(Cell cell, String fieldName, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        try {
            if (cell.getCellType() == CellType.NUMERIC && !DateUtil.isCellDateFormatted(cell)) {
                return BigDecimal.valueOf(cell.getNumericCellValue());
            }
            return new BigDecimal(cellString(cell).replace(",", "."));
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }

    public static LocalDate cellDate(Cell cell, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        if (cell.getCellType() == CellType.NUMERIC && DateUtil.isCellDateFormatted(cell)) {
            return cell.getLocalDateTimeCellValue().toLocalDate();
        }
        return parseDate(cellString(cell), rowNumber);
    }

    public static LocalDateTime cellDateTime(Cell cell, int rowNumber) {
        if (cell == null || cell.getCellType() == CellType.BLANK || cellString(cell).isBlank()) {
            return null;
        }
        if (cell.getCellType() == CellType.NUMERIC && DateUtil.isCellDateFormatted(cell)) {
            return cell.getLocalDateTimeCellValue();
        }
        return parseDateTime(cellString(cell), rowNumber);
    }

    public static boolean isBlankRow(Row row) {
        for (int c = 0; c <= 5; c++) {
            Cell cell = row.getCell(c);
            if (cell != null && cell.getCellType() != CellType.BLANK && !cellString(cell).isBlank()) {
                return false;
            }
        }
        return true;
    }

    public static String stripBom(String text) {
        return text.startsWith("\uFEFF") ? text.substring(1) : text;
    }

    public static char detectDelimiter(String header) {
        int tabs = header.length() - header.replace("\t", "").length();
        int semis = header.length() - header.replace(";", "").length();
        int commas = header.length() - header.replace(",", "").length();
        if (tabs >= semis && tabs >= commas && tabs > 0) {
            return '\t';
        }
        if (semis >= commas && semis > 0) {
            return ';';
        }
        return ',';
    }

    public static String col(String[] cols, int index) {
        return index < cols.length ? cols[index].trim() : "";
    }

    public static boolean isBlankTextRow(String[] cols) {
        for (int i = 0; i <= 5; i++) {
            if (!col(cols, i).isBlank()) {
                return false;
            }
        }
        return true;
    }

    public static LocalDate parseDate(String text, int rowNumber) {
        try {
            return LocalDate.parse(text);
        } catch (Exception e) {
            try {
                return LocalDate.parse(text, DateTimeFormatter.ofPattern("dd/MM/yyyy"));
            } catch (Exception ex) {
                throw new AppException("INVALID_DATE",
                        "Dòng %d: ngày không hợp lệ (dùng yyyy-MM-dd)".formatted(rowNumber),
                        HttpStatus.BAD_REQUEST);
            }
        }
    }

    public static LocalDateTime parseDateTime(String text, int rowNumber) {
        for (String pattern : new String[]{"yyyy-MM-dd HH:mm:ss", "dd/MM/yyyy HH:mm:ss",
                "yyyy-MM-dd HH:mm", "dd/MM/yyyy HH:mm"}) {
            try {
                return LocalDateTime.parse(text, DateTimeFormatter.ofPattern(pattern));
            } catch (Exception ignored) {
            }
        }
        throw new AppException("INVALID_DATETIME",
                "Dòng %d: thời gian không hợp lệ (dùng yyyy-MM-dd HH:mm:ss)".formatted(rowNumber),
                HttpStatus.BAD_REQUEST);
    }

    public static BigDecimal parseDecimal(String text, String fieldName, int rowNumber) {
        try {
            return new BigDecimal(text.replace(",", "."));
        } catch (NumberFormatException e) {
            throw new AppException("INVALID_NUMBER",
                    "Dòng %d: %s không phải số".formatted(rowNumber, fieldName), HttpStatus.BAD_REQUEST);
        }
    }
}
