package com.smallbizmanager.backend.service;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HexFormat;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.SePayWebhookRequest;
import com.smallbizmanager.backend.dto.response.BankWebhookResult;
import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.BankTransactionStatus;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BankTransactionRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.experimental.NonFinal;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class BankWebhookService {

    static Pattern INVOICE_CODE_PATTERN = Pattern.compile("HD\\d{13}");

    BankTransactionRepository bankTransactionRepository;
    InvoiceRepository invoiceRepository;
    InvoiceService invoiceService;

    @Value("${sepay.webhook-secret:}")
    @NonFinal
    String webhookSecret;

    static DateTimeFormatter SEPAY_TIME_FORMAT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    @Transactional
    public BankWebhookResult handle(String rawBody, String signature, String timestamp, SePayWebhookRequest payload) {
        verifySignature(rawBody, signature, timestamp);

        // chỉ xử lý tiền vào
        if (!"in".equalsIgnoreCase(payload.transferType())) {
            return new BankWebhookResult(null, null, null, "Bỏ qua giao dịch không phải tiền vào");
        }
        if (payload.id() == null) {
            throw new AppException("MISSING_TXN_ID", "Thiếu mã giao dịch SePay", HttpStatus.BAD_REQUEST);
        }
        if (payload.transferAmount() == null) {
            throw new AppException("MISSING_AMOUNT", "Thiếu số tiền giao dịch", HttpStatus.BAD_REQUEST);
        }
        String txnId = String.valueOf(payload.id());

        // idempotency
        Optional<BankTransaction> duplicate = bankTransactionRepository.findByTxnId(txnId);
        if (duplicate.isPresent()) {
            BankTransaction existing = duplicate.get();
            return new BankWebhookResult(
                    existing.getStatus(),
                    existing.getTxnId(),
                    existing.getMatchedInvoice() != null ? existing.getMatchedInvoice().getCode() : null,
                    "Giao dịch đã xử lý trước đó");
        }

        BankTransaction bankTransaction = new BankTransaction();
        bankTransaction.setTxnId(txnId);
        bankTransaction.setReferenceCode(payload.referenceCode());
        bankTransaction.setAccountNumber(payload.accountNumber());
        bankTransaction.setAmount(payload.transferAmount());
        bankTransaction.setContent(payload.content());
        bankTransaction.setBankTime(parseBankTime(payload.transactionDate()));
        bankTransaction.setStatus(BankTransactionStatus.UNMATCHED);
        bankTransaction.setRawPayload(rawBody);
        try {
            bankTransaction = bankTransactionRepository.save(bankTransaction);
        } catch (DataIntegrityViolationException ex) {
            log.warn("Webhook {} insert trùng, đọc lại kết quả cũ", txnId);
            BankTransaction existing = bankTransactionRepository.findByTxnId(txnId)
                    .orElseThrow(() -> ex);
            return new BankWebhookResult(
                    existing.getStatus(),
                    existing.getTxnId(),
                    existing.getMatchedInvoice() != null ? existing.getMatchedInvoice().getCode() : null,
                    "Giao dịch đã xử lý trước đó");
        }

        // mã đơn
        String invoiceCode = (payload.code() == null || payload.code().isBlank())
                ? extractInvoiceCode(payload.content())
                : payload.code().trim();
        bankTransaction.setPaymentCode(invoiceCode);

        if (invoiceCode == null) {
            bankTransactionRepository.save(bankTransaction);
            log.info("Webhook {} không có mã đơn, chờ gán tay", txnId);
            return new BankWebhookResult(BankTransactionStatus.UNMATCHED, txnId, null, "Không tìm thấy mã đơn, chờ kế toán gán tay");
        }

        Optional<Invoice> invoiceOpt = invoiceRepository.findByCode(invoiceCode);
        if (invoiceOpt.isEmpty()) {
            bankTransactionRepository.save(bankTransaction);
            log.info("Webhook {} mã đơn {} không tồn tại, chờ gán tay", txnId, invoiceCode);
            return new BankWebhookResult(BankTransactionStatus.UNMATCHED, txnId, null, "Mã đơn không tồn tại, chờ kế toán gán tay");
        }

        Invoice invoice = invoiceOpt.get();
        if (invoice.getStatus() == InvoiceStatus.COMPLETED) {
            // invoice đã thanh toán, nhưng có giao dịch thanh toán lần 2 (kiểu quét QR lần 2 ấy)
            bankTransaction.setStatus(BankTransactionStatus.NEEDS_REFUND);
            bankTransaction.setMatchedInvoice(invoice);
            bankTransactionRepository.save(bankTransaction);

            log.warn("Giao dịch {} tiếp tục chuyển tiền vào hóa đơn {} đã thanh toán. Cần đối soát/hoàn tiền.", txnId, invoiceCode);

            return new BankWebhookResult(
                BankTransactionStatus.NEEDS_REFUND,
                txnId,
                invoiceCode,
                "Hóa đơn đã thanh toán trước đó; giao dịch mới cần đối soát và xử lý hoàn tiền"
            );
        }
        if (invoice.getStatus() != InvoiceStatus.DRAFT) {
            // CANCELLED (thường là trả sau khi hết hạn): tiền đã về, cần hoàn hoặc tạo đơn mới
            bankTransaction.setStatus(BankTransactionStatus.NEEDS_REFUND);
            bankTransaction.setMatchedInvoice(invoice);
            bankTransactionRepository.save(bankTransaction);
            log.warn("Webhook {} tiền về cho đơn đã hủy {}, cần xử lý hoàn tiền", txnId, invoiceCode);
            return new BankWebhookResult(BankTransactionStatus.NEEDS_REFUND, txnId, invoiceCode, "Đơn đã hủy, cần hoàn tiền hoặc tạo đơn mới");
        }

        if (payload.transferAmount().compareTo(invoice.getTotalAmount()) != 0) {
            bankTransaction.setStatus(BankTransactionStatus.AMOUNT_MISMATCH);
            bankTransaction.setMatchedInvoice(invoice);
            bankTransactionRepository.save(bankTransaction);
            log.warn("Webhook {} lệch tiền: CK {} / đơn {}", txnId, payload.transferAmount(), invoice.getTotalAmount());
            return new BankWebhookResult(BankTransactionStatus.AMOUNT_MISMATCH, txnId, invoiceCode, "Lệch số tiền, giữ đơn chờ thu ngân xử lý");
        }

        try {
            invoiceService.autoConfirmTransfer(invoice.getId());
        } catch (AppException ex) {
            // đọc lại trạng thái để phân loại đúng
            InvoiceStatus now = invoiceRepository.findById(invoice.getId())
                    .map(Invoice::getStatus).orElse(null);
            if (now == InvoiceStatus.COMPLETED) {
                bankTransaction.setStatus(BankTransactionStatus.MATCHED);
                bankTransaction.setMatchedInvoice(invoice);
                bankTransactionRepository.save(bankTransaction);
                return new BankWebhookResult(BankTransactionStatus.MATCHED, txnId, invoiceCode, "Đơn đã hoàn tất (xác nhận tay trước đó)");
            }
            bankTransaction.setStatus(BankTransactionStatus.NEEDS_REFUND);
            bankTransaction.setMatchedInvoice(invoice);
            bankTransactionRepository.save(bankTransaction);
            log.warn("Webhook {} không auto-confirm được ({}), cần xử lý tay", txnId, ex.getCode());
            return new BankWebhookResult(BankTransactionStatus.NEEDS_REFUND, txnId, invoiceCode, "Không tự xác nhận được, cần xử lý tay");
        }

        bankTransaction.setStatus(BankTransactionStatus.MATCHED);
        bankTransaction.setMatchedInvoice(invoice);
        bankTransactionRepository.save(bankTransaction);
        log.info("Webhook {} auto-confirm đơn {} thành công", txnId, invoiceCode);
        return new BankWebhookResult(BankTransactionStatus.MATCHED, txnId, invoiceCode, "Đối soát và hoàn tất đơn thành công");
    }

    private void verifySignature(String rawBody, String signature, String timestamp) {
        if (webhookSecret == null || webhookSecret.isBlank()) {
            log.error("Chưa cấu hình SEPAY_WEBHOOK_SECRET, từ chối webhook");
            throw new AppException("WEBHOOK_NOT_CONFIGURED", "Webhook chưa được cấu hình", HttpStatus.UNAUTHORIZED);
        }
        if (signature == null || signature.isBlank()) {
            throw new AppException("INVALID_SIGNATURE", "Thiếu chữ ký webhook", HttpStatus.UNAUTHORIZED);
        }
        if (timestamp == null || timestamp.isBlank()) {
            throw new AppException("INVALID_SIGNATURE", "Thiếu timestamp webhook", HttpStatus.UNAUTHORIZED);
        }

        long ts;
        try {
            ts = Long.parseLong(timestamp.trim());
        } catch (NumberFormatException ex) {
            throw new AppException("INVALID_SIGNATURE", "Timestamp webhook không hợp lệ", HttpStatus.UNAUTHORIZED);
        }
        // SePay yêu cầu từ chối nếu lệch quá 300s so với giờ server
        if (Math.abs(Instant.now().getEpochSecond() - ts) > 300) {
            throw new AppException("INVALID_SIGNATURE", "Webhook đã hết hạn", HttpStatus.UNAUTHORIZED);
        }

        try {
            String sig = signature.trim();
            if (sig.regionMatches(true, 0, "sha256=", 0, 7)) {
                sig = sig.substring(7);
            }
            // Input ký = "{timestamp}.{raw_body}"
            String signedContent = timestamp.trim() + "." + rawBody;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(webhookSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            String expected = HexFormat.of().formatHex(mac.doFinal(signedContent.getBytes(StandardCharsets.UTF_8)));
            if (!MessageDigest.isEqual(expected.getBytes(StandardCharsets.UTF_8), sig.getBytes(StandardCharsets.UTF_8))) {
                throw new AppException("INVALID_SIGNATURE", "Chữ ký webhook không hợp lệ", HttpStatus.UNAUTHORIZED);
            }
        } catch (AppException ex) {
            throw ex;
        } catch (Exception ex) {
            log.error("Lỗi verify chữ ký webhook: {}", ex.getMessage());
            throw new AppException("INVALID_SIGNATURE", "Chữ ký webhook không hợp lệ", HttpStatus.UNAUTHORIZED);
        }
    }

    private String extractInvoiceCode(String content) {
        if (content == null) {
            return null;
        }
        Matcher matcher = INVOICE_CODE_PATTERN.matcher(content.toUpperCase());
        return matcher.find() ? matcher.group() : null;
    }

    private LocalDateTime parseBankTime(String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        try {
            return LocalDateTime.parse(raw.trim(), SEPAY_TIME_FORMAT);
        } catch (Exception ignored) {
        }
        try {
            return LocalDateTime.parse(raw.trim());
        } catch (Exception ignored) {
        }
        try {
            return LocalDate.parse(raw.trim()).atStartOfDay();
        } catch (Exception ignored) {
        }
        log.warn("Không parse được bank_time: {}", raw);
        return null;
    }
}
