package com.smallbizmanager.backend.util;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.http.HttpStatus;

import com.smallbizmanager.backend.exception.AppException;

import lombok.experimental.UtilityClass;

// Build chuỗi VietQR động (chuẩn EMVCo/NAPAS) offline, không gọi API ngoài
// FE nhận chuỗi này rồi render thành ảnh QR bằng thư viện
// Cấu trúc: 00=01, 01=12 (động), 38=TK thụ hưởng (GUID A000000727 + BIN + số TK),
// 53=704 (VND), 54=số tiền, 58=VN, 62={08=nội dung}, 63=CRC16
@UtilityClass
public class VietQrUtil {

    // QRIBFTTA = TK cá nhân; TK công ty dùng QRIBFTTC (mở rộng sau nếu cần)
    static String SERVICE_CODE_PERSONAL = "QRIBFTTA";

    public String buildDynamicQr(String bankBin, String accountNo, BigDecimal amount, String message) {
        if (bankBin == null || !bankBin.matches("^\\d{6}$")) {
            throw new AppException("BANK_NOT_CONFIGURED", "Mã BIN ngân hàng thụ hưởng chưa đúng (6 số)", HttpStatus.CONFLICT);
        }
        if (accountNo == null || !accountNo.matches("^[0-9]{6,19}$")) {
            throw new AppException("BANK_NOT_CONFIGURED", "Số tài khoản thụ hưởng chưa đúng", HttpStatus.CONFLICT);
        }
        if (amount == null || amount.compareTo(BigDecimal.ZERO) <= 0) {
            throw new AppException("INVALID_AMOUNT", "Số tiền QR phải lớn hơn 0", HttpStatus.BAD_REQUEST);
        }
        if (message == null || message.isBlank()) {
            throw new AppException("INVALID_QR_MESSAGE", "Nội dung chuyển khoản không được để trống", HttpStatus.BAD_REQUEST);
        }

        String amountStr = amount.setScale(0, RoundingMode.HALF_UP).toPlainString();
        String cleanMessage = message.trim().replaceAll("\\s+", " ");
        if (cleanMessage.length() > 80) {
            cleanMessage = cleanMessage.substring(0, 80);
        }

        String beneficiary = field("00", bankBin) + field("01", accountNo);
        String merchantAccount = field("00", "A000000727") + field("01", beneficiary) + field("02", SERVICE_CODE_PERSONAL);

        String payload = field("00", "01")
                + field("01", "12")
                + field("38", merchantAccount)
                + field("53", "704")
                + field("54", amountStr)
                + field("58", "VN")
                + field("62", field("08", cleanMessage))
                + "6304";

        return payload + crc16Hex(payload);
    }

    private String field(String id, String value) {
        return id + String.format("%02d", value.length()) + value;
    }

    // CRC16-CCITT-FALSE (poly 0x1021, init 0xFFFF)
    private String crc16Hex(String data) {
        int crc = 0xFFFF;
        for (byte b : data.getBytes(java.nio.charset.StandardCharsets.UTF_8)) {
            crc ^= (b & 0xFF) << 8;
            for (int i = 0; i < 8; i++) {
                crc = (crc & 0x8000) != 0 ? ((crc << 1) ^ 0x1021) : (crc << 1);
                crc &= 0xFFFF;
            }
        }
        return String.format("%04X", crc);
    }
}
