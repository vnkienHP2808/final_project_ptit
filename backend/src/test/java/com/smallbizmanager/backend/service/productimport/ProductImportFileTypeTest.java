package com.smallbizmanager.backend.service.productimport;

import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.CSV;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.DOCX;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.EXCEL;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.JPEG;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.MARKDOWN;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.PDF;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.PNG;
import static com.smallbizmanager.backend.service.productimport.ProductImportFileType.TXT;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.exception.AppException;

// Loại file nhập (spec 2026-11-27-product-import §7): đuôi và nội dung đầu file phải khớp, giới hạn dung lượng theo loại
class ProductImportFileTypeTest {

    private static final byte[] ZIP = { 'P', 'K', 3, 4, 20 };
    private static final byte[] JPG_BYTES = { (byte) 0xFF, (byte) 0xD8, (byte) 0xFF, (byte) 0xE0, 0 };
    private static final byte[] PNG_BYTES = { (byte) 0x89, 'P', 'N', 'G', '\r', '\n', 0x1A, '\n', 0 };

    private static byte[] text(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static String error(String name, byte[] bytes) {
        return assertThrows(AppException.class, () -> ProductImportFileType.of(name, bytes)).getMessage();
    }

    @Test
    void of_theoDuoiVaNoiDung() {
        assertEquals(EXCEL, ProductImportFileType.of("Bang Gia.XLSX", ZIP));
        assertEquals(CSV, ProductImportFileType.of("a.csv", text("Tên hàng;ĐVT")));
        assertEquals(TXT, ProductImportFileType.of("a.txt", text("Nước suối")));
        assertEquals(MARKDOWN, ProductImportFileType.of("gia.md", text("| Tên |")));
        assertEquals(DOCX, ProductImportFileType.of("gia.docx", ZIP));
        assertEquals(PDF, ProductImportFileType.of("gia.pdf", text("%PDF-1.7 ...")));
        assertEquals(PDF, ProductImportFileType.of("gia.pdf", text("\n\n%PDF-1.4 có vài byte trước đầu file")));
        assertTrue(PDF.document());
        assertEquals(JPEG, ProductImportFileType.of("Bang gia.JPG", JPG_BYTES));
        assertEquals(JPEG, ProductImportFileType.of("anh.jpeg", JPG_BYTES));
        assertEquals(PNG, ProductImportFileType.of("chup-man-hinh.png", PNG_BYTES));
        assertTrue(JPEG.document());
        assertTrue(PNG.document());
        assertTrue(MARKDOWN.document());
        assertFalse(TXT.document());
    }

    @Test
    void of_noiDungKhongDungLoai_baoLoi() {
        assertEquals("Nội dung file không đúng định dạng PDF, vui lòng kiểm tra lại", error("gia.pdf", text("MZ...")));
        assertEquals("Nội dung file không đúng định dạng Word (.docx), vui lòng kiểm tra lại",
                error("gia.docx", text("%PDF-1.4")));
        assertEquals("Nội dung file không đúng định dạng ảnh JPG hoặc PNG, vui lòng kiểm tra lại",
                error("anh.png", text("MZ")));
    }

    // điện thoại, Zalo, Chrome hay lưu sai đuôi: PNG thành .jpg, JPEG thành .png hoặc .jfif
    @Test
    void of_anhChonLoaiTheoNoiDung_jfifLaJpeg() {
        assertEquals(PNG, ProductImportFileType.of("anh.jpg", PNG_BYTES));
        assertEquals(JPEG, ProductImportFileType.of("anh.png", JPG_BYTES));
        assertEquals(JPEG, ProductImportFileType.of("Ảnh từ Chrome.JFIF", JPG_BYTES));
        assertEquals("Nội dung file không đúng định dạng ảnh JPG hoặc PNG, vui lòng kiểm tra lại",
                error("anh.jpg", text("RIFF\0\0\0\0WEBPVP8 ")));
        assertEquals("File .md, .docx, PDF, ảnh tối đa 10 MB",
                error("anh.jfif", new byte[(int) ProductImportFileType.DOCUMENT_MAX_BYTES + 1]));
    }

    @Test
    void of_wordCuVaDuoiLa_baoRo() {
        assertEquals("File Word cũ (.doc) chưa đọc được. Trong Word chọn Lưu thành → Word Document (.docx) rồi tải lên lại",
                error("gia.doc", ZIP));
        assertEquals("Vui lòng tải file Excel (.xlsx, .xls), CSV (.csv, .txt), Markdown (.md), Word (.docx), PDF hoặc "
                + "ảnh (.jpg, .png)", error("setup.exe", ZIP));
        assertEquals("Ảnh HEIC (iPhone) chưa đọc được. Trên điện thoại chọn chia sẻ ảnh dạng JPG, hoặc chụp màn hình "
                + "ảnh đó rồi tải lên", error("IMG_0001.HEIC", ZIP));
    }

    @Test
    void of_gioiHanDungLuongTheoLoai() {
        byte[] overSheet = new byte[(int) ProductImportFileType.SHEET_MAX_BYTES + 1];
        AppException sheet = assertThrows(AppException.class, () -> ProductImportFileType.of("a.xlsx", overSheet));
        assertEquals("FILE_TOO_LARGE", sheet.getCode());
        assertEquals("File Excel/CSV tối đa 1 MB. File lớn hơn vui lòng tách thành nhiều file", sheet.getMessage());

        byte[] bigPdf = new byte[(int) ProductImportFileType.SHEET_MAX_BYTES + 1];
        System.arraycopy(text("%PDF-"), 0, bigPdf, 0, 5);
        assertEquals(PDF, ProductImportFileType.of("a.pdf", bigPdf));

        byte[] overDocument = new byte[(int) ProductImportFileType.DOCUMENT_MAX_BYTES + 1];
        assertEquals("File .md, .docx, PDF, ảnh tối đa 10 MB", error("a.md", overDocument));
    }
}
