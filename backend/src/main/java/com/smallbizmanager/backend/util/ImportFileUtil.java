package com.smallbizmanager.backend.util;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiFunction;
import java.util.regex.Pattern;

import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.DateUtil;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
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

    public static String emptyToNull(String text) {
        return text == null || text.isBlank() ? null : text.trim();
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

    public static String parseDirection(String text, int rowNumber) {
        if (text == null || text.isBlank()) {
            return null;
        }
        String dir = text.trim().toUpperCase();
        if (dir.equals("IN") || dir.equals("I") || dir.equals("VAO") || dir.equals("VÀO")) {
            return "IN";
        }
        if (dir.equals("OUT") || dir.equals("O") || dir.equals("RA")) {
            return "OUT";
        }
        throw new AppException("INVALID_DIRECTION",
                "Dòng %d: kiểu quẹt không hợp lệ (IN/OUT)".formatted(rowNumber), HttpStatus.BAD_REQUEST);
    }

    // khung đọc sheet đầu của file excel: bỏ dòng tiêu đề + dòng trống,
    // mapper biến (dòng, số dòng) thành object của bên gọi
    public static <T> List<T> readExcel(InputStream in, BiFunction<Row, Integer, T> mapper) {
        List<T> rows = new ArrayList<>();
        try (Workbook wb = WorkbookFactory.create(in)) {
            Sheet sheet = wb.getSheetAt(0);
            for (int i = 1; i <= sheet.getLastRowNum(); i++) {
                Row row = sheet.getRow(i);
                if (row == null || isBlankRow(row)) {
                    continue;
                }
                rows.add(mapper.apply(row, i + 1));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "File Excel không đọc được, vui lòng kiểm tra lại", HttpStatus.BAD_REQUEST);
        }
        return rows;
    }

    // khung đọc csv/txt: tự nhận dấu phân cách ở dòng tiêu đề,
    // mapper biến (mảng cột, số dòng) thành object của bên gọi
    public static <T> List<T> readText(InputStream in, BiFunction<String[], Integer, T> mapper) {
        List<T> rows = new ArrayList<>();
        try (BufferedReader br = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            String header = br.readLine();
            if (header == null) {
                return rows;
            }
            char delimiter = detectDelimiter(stripBom(header));
            String line;
            int rowNumber = 1;
            while ((line = br.readLine()) != null) {
                rowNumber++;
                if (line.isBlank()) {
                    continue;
                }
                String[] cols = line.split(Pattern.quote(String.valueOf(delimiter)), -1);
                if (isBlankTextRow(cols)) {
                    continue;
                }
                rows.add(mapper.apply(cols, rowNumber));
            }
        } catch (AppException e) {
            throw e;
        } catch (Exception e) {
            throw new AppException("INVALID_FILE_FORMAT",
                    "Vui lòng upload file Excel (.xlsx, .xls) hoặc CSV (.csv, .txt)", HttpStatus.BAD_REQUEST);
        }
        return rows;
    }
}
