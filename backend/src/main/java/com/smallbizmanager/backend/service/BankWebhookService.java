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
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.SePayWebhookRequest;
import com.smallbizmanager.backend.dto.response.BankWebhookResult;
import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.BankTransactionStatus;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;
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

    // mỗi hóa đơn chỉ được tự hoàn tất khi khách chuyển đủ tiền 1 lần -- dạng quét ở các siêu thị/cửa hàng tiện lợi 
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
            return duplicateResult(duplicate.get());
        }

        // insert an toàn bằng ON CONFLICT DO NOTHING, tự xử lý cả trường hợp 2 webhook trùng gửi đồng thời
        LocalDateTime bankTime = parseBankTime(payload.transactionDate());
        int inserted = bankTransactionRepository.insertIfAbsent(
                txnId,
                payload.referenceCode(),
                payload.accountNumber(),
                payload.transferAmount(),
                payload.content(),
                bankTime,
                rawBody);
        if (inserted == 0) {
            BankTransaction existing = bankTransactionRepository.findByTxnId(txnId)
                    .orElseThrow(() -> new AppException(
                            "BANK_TRANSACTION_NOT_FOUND",
                            "Không đọc được giao dịch trùng",
                            HttpStatus.CONFLICT));
            return duplicateResult(existing);
        }

        BankTransaction bankTransaction = bankTransactionRepository.findByTxnId(txnId)
                .orElseThrow(() -> new AppException(
                        "BANK_TRANSACTION_NOT_FOUND",
                        "Không tìm thấy giao dịch vừa ghi",
                        HttpStatus.INTERNAL_SERVER_ERROR));

        // xác định mã đơn
        String payloadCode = (payload.code() == null || payload.code().isBlank())
                ? null
                : payload.code().trim();
        String contentCode = extractInvoiceCode(payload.content());

        Optional<Invoice> invoiceOpt = Optional.empty();
        String matchedCode = null;
        if (payloadCode != null) {
            invoiceOpt = invoiceRepository.findByCodeForUpdate(payloadCode);
            if (invoiceOpt.isPresent()) {
                matchedCode = payloadCode;
            }
        }
        if (invoiceOpt.isEmpty() && contentCode != null && !contentCode.equals(payloadCode)) {
            invoiceOpt = invoiceRepository.findByCodeForUpdate(contentCode);
            if (invoiceOpt.isPresent()) {
                matchedCode = contentCode;
            }
        }

        String invoiceCode = matchedCode != null
                ? matchedCode
                : (payloadCode != null ? payloadCode : contentCode);
        bankTransaction.setPaymentCode(invoiceCode);

        if (invoiceCode == null) {
            bankTransaction.setNote("Không tìm thấy mã đơn trong nội dung chuyển khoản");
            bankTransactionRepository.save(bankTransaction);
            log.info("Webhook {} không có mã đơn, chờ gán tay", txnId);
            return new BankWebhookResult(BankTransactionStatus.UNMATCHED, txnId, null, "Không tìm thấy mã đơn, chờ kế toán gán tay");
        }

        if (invoiceOpt.isEmpty()) {
            bankTransaction.setNote("Mã đơn " + invoiceCode + " không tồn tại");
            bankTransactionRepository.save(bankTransaction);
            log.info("Webhook {} mã đơn {} không tồn tại, chờ gán tay", txnId, invoiceCode);
            return new BankWebhookResult(BankTransactionStatus.UNMATCHED, txnId, null, "Mã đơn không tồn tại, chờ kế toán gán tay");
        }

        Invoice invoice = invoiceOpt.get();

        // chỉ hóa đơn bán hàng thanh toán chuyển khoản
        if (invoice.getType() != InvoiceType.SALE || invoice.getPaymentMethod() != PaymentMethod.TRANSFER) {
            return markNeedsRefund(
                    bankTransaction,
                    invoice,
                    txnId,
                    invoiceCode,
                    "Hóa đơn không phải đơn bán thanh toán chuyển khoản; cần xử lý tay",
                    "Hóa đơn không phải đơn bán thanh toán chuyển khoản, cần xử lý tay");
        }

        boolean sameAmount = payload.transferAmount().compareTo(invoice.getTotalAmount()) == 0;

        if (invoice.getStatus() == InvoiceStatus.COMPLETED) {
            // chưa có giao dịch MATCHED nào + đúng tiền => thu ngân đã xác nhận tay trước khi webhook về
            boolean alreadyMatched = bankTransactionRepository
                    .existsByMatchedInvoice_IdAndStatus(invoice.getId(), BankTransactionStatus.MATCHED);

            if (!alreadyMatched && sameAmount) {
                bankTransaction.setStatus(BankTransactionStatus.MATCHED);
                bankTransaction.setMatchedInvoice(invoice);
                bankTransaction.setNote("Đơn đã được xác nhận thanh toán trước đó");
                bankTransactionRepository.save(bankTransaction);
                log.info("Webhook {} khớp đơn {} đã được xác nhận tay trước đó", txnId, invoiceCode);
                return new BankWebhookResult(
                        BankTransactionStatus.MATCHED,
                        txnId,
                        invoiceCode,
                        "Đơn đã hoàn tất (xác nhận tay trước đó)");
            }

            String reason = alreadyMatched
                    ? "Hóa đơn đã được thanh toán bởi giao dịch khác; cần đối soát/hoàn tiền"
                    : "Hóa đơn đã hoàn tất nhưng số tiền chuyển không khớp; cần đối soát/hoàn tiền";
            return markNeedsRefund(
                    bankTransaction,
                    invoice,
                    txnId,
                    invoiceCode,
                    reason,
                    "Hóa đơn đã thanh toán trước đó; giao dịch mới cần đối soát và xử lý hoàn tiền");
        }

        if (invoice.getStatus() == InvoiceStatus.CANCELLED) {
            return markNeedsRefund(
                    bankTransaction,
                    invoice,
                    txnId,
                    invoiceCode,
                    "Tiền về cho đơn đã hủy; cần hoàn tiền hoặc tạo đơn mới",
                    "Đơn đã hủy, cần hoàn tiền hoặc tạo đơn mới");
        }

        if (invoice.getStatus() != InvoiceStatus.DRAFT) {
            return markNeedsRefund(
                    bankTransaction,
                    invoice,
                    txnId,
                    invoiceCode,
                    "Hóa đơn ở trạng thái " + invoice.getStatus() + "; cần xử lý tay",
                    "Hóa đơn không ở trạng thái chờ thanh toán, cần xử lý tay");
        }

        if (!sameAmount) {
            bankTransaction.setStatus(BankTransactionStatus.AMOUNT_MISMATCH);
            bankTransaction.setMatchedInvoice(invoice);
            bankTransaction.setNote("Lệch số tiền chuyển khoản so với tổng hóa đơn; chờ thu ngân xử lý");
            bankTransactionRepository.save(bankTransaction);
            log.warn("Webhook {} lệch tiền: CK {} / đơn {}", txnId, payload.transferAmount(), invoice.getTotalAmount());
            return new BankWebhookResult(BankTransactionStatus.AMOUNT_MISMATCH, txnId, invoiceCode, "Lệch số tiền, giữ đơn chờ thu ngân xử lý");
        }

        invoiceService.autoConfirmTransfer(invoice.getId());

        bankTransaction.setStatus(BankTransactionStatus.MATCHED);
        bankTransaction.setMatchedInvoice(invoice);
        bankTransactionRepository.save(bankTransaction);
        log.info("Webhook {} auto-confirm đơn {} thành công", txnId, invoiceCode);
        return new BankWebhookResult(BankTransactionStatus.MATCHED, txnId, invoiceCode, "Đối soát và hoàn tất đơn thành công");
    }

    private BankWebhookResult duplicateResult(BankTransaction existing) {
        return new BankWebhookResult(
                existing.getStatus(),
                existing.getTxnId(),
                existing.getMatchedInvoice() != null ? existing.getMatchedInvoice().getCode() : null,
                "Giao dịch đã xử lý trước đó");
    }

    private BankWebhookResult markNeedsRefund(
                BankTransaction bankTransaction,
                Invoice invoice,
                String txnId,
                String invoiceCode,
                String note,
                String message) {
        bankTransaction.setStatus(BankTransactionStatus.NEEDS_REFUND);
        bankTransaction.setMatchedInvoice(invoice);
        bankTransaction.setNote(note);
        bankTransactionRepository.save(bankTransaction);
        log.warn("Webhook {} cần xử lý tay cho hóa đơn {}: {}", txnId, invoiceCode, note);
        return new BankWebhookResult(BankTransactionStatus.NEEDS_REFUND, txnId, invoiceCode, message);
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
