package com.smallbizmanager.backend.service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.ResolveBankTransactionRequest;
import com.smallbizmanager.backend.dto.response.BankTransactionDetail;
import com.smallbizmanager.backend.dto.response.BankTransactionSummary;
import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.BankTransactionStatus;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.exception.InvoiceConfirmFailedException;
import com.smallbizmanager.backend.repository.BankTransactionRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;

import jakarta.persistence.criteria.Predicate;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class BankTransactionService {

    static Set<BankTransactionStatus> RESOLVABLE_STATUSES = EnumSet.of(
        BankTransactionStatus.UNMATCHED,
        BankTransactionStatus.AMOUNT_MISMATCH,
        BankTransactionStatus.NEEDS_REFUND
    );

    BankTransactionRepository bankTransactionRepository;
    InvoiceRepository invoiceRepository;
    InvoiceService invoiceService;

    @Transactional(readOnly = true)
    public Page<BankTransactionSummary> getBankTransactionHistory(BankTransactionStatus status, LocalDate date, Pageable pageable){

        LocalDateTime startDate = date == null
            ? null
            : date.atStartOfDay();

        LocalDateTime endDate = date == null
                ? null
                : date.plusDays(1).atStartOfDay();

        // Dùng Specification thay cho JPQL có tham số nullable: PostgreSQL không
        // suy luận được kiểu của tham số LocalDateTime khi giá trị là null.
        Specification<BankTransaction> specification = (root, query, criteriaBuilder) -> {
            List<Predicate> predicates = new ArrayList<>();

            if (status != null) {
                predicates.add(criteriaBuilder.equal(root.get("status"), status));
            }
            if (startDate != null) {
                predicates.add(criteriaBuilder.greaterThanOrEqualTo(root.get("bankTime"), startDate));
            }
            if (endDate != null) {
                predicates.add(criteriaBuilder.lessThan(root.get("bankTime"), endDate));
            }

            return criteriaBuilder.and(predicates.toArray(Predicate[]::new));
        };

        Page<BankTransaction> page = bankTransactionRepository.findAll(specification, pageable);
        return page.map(
            bt -> toBankTransactionSummary(bt)
        );
    }

    @Transactional(readOnly = true)
    public BankTransactionDetail getBankTransactionDetail(Long id) {
        BankTransaction bt = bankTransactionRepository.findById(id)
                .orElseThrow(() -> new AppException("BANK_TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch ngân hàng", HttpStatus.NOT_FOUND));

        Invoice invoice = bt.getMatchedInvoice();
        return new BankTransactionDetail(
            toBankTransactionSummary(bt),
            invoice == null ? null : invoice.getCode(),
            invoice == null ? null : invoice.getStatus(),
            invoice == null ? null : invoice.getTotalAmount()
        );
    }

    // InvoiceConfirmFailedException: trạng thái NEEDS_REFUND đã ghi phải được lưu dù trả lỗi về
    @Transactional(noRollbackFor = InvoiceConfirmFailedException.class)
    public void resolveBankTransaction(Long id, ResolveBankTransactionRequest request, Long userId) {
        BankTransaction bt = bankTransactionRepository.findByIdForUpdate(id)
                .orElseThrow(() -> new AppException("BANK_TRANSACTION_NOT_FOUND", "Không tìm thấy giao dịch ngân hàng", HttpStatus.NOT_FOUND));
 
        if (!RESOLVABLE_STATUSES.contains(bt.getStatus())) {
            throw new AppException("BANK_TRANSACTION_NOT_RESOLVABLE",
                    "Giao dịch đang ở trạng thái " + bt.getStatus() + ", không thể xử lý tay",
                    HttpStatus.CONFLICT);
        }
 
        // ghi chú gán trước để vẫn được lưu khi xác nhận đơn lỗi (giao dịch chuyển NEEDS_REFUND)
        if (request.note() != null && !request.note().isBlank()) {
            bt.setNote(request.note().trim());
        }

        switch (request.action()) {
            case ASSIGN_INVOICE -> assignInvoice(bt, request, userId);
            case MARK_REFUNDED -> bt.setStatus(BankTransactionStatus.REFUNDED);
        }
        bankTransactionRepository.save(bt);
    }
 
    private void assignInvoice(BankTransaction bt, ResolveBankTransactionRequest request, Long userId) {
        Long invoiceId = request.invoiceId();
        if (invoiceId == null) {
            throw new AppException("MISSING_INVOICE_ID", "Cần chọn hóa đơn để gán", HttpStatus.BAD_REQUEST);
        }

        Invoice invoice = invoiceRepository.findById(invoiceId)
                .orElseThrow(() -> new AppException("INVOICE_NOT_FOUND", "Không tìm thấy hóa đơn", HttpStatus.NOT_FOUND));
 
        if (bankTransactionRepository.existsByMatchedInvoice_IdAndStatus(invoiceId, BankTransactionStatus.MATCHED)) {
            throw new AppException("INVOICE_ALREADY_PAID", "Hóa đơn đã được đối soát với một giao dịch khác", HttpStatus.CONFLICT);
        }
 
        if (invoice.getStatus() != InvoiceStatus.DRAFT && invoice.getStatus() != InvoiceStatus.COMPLETED) {
            throw new AppException("INVOICE_NOT_PAYABLE", "Hóa đơn ở trạng thái " + invoice.getStatus() + ", không thể gán giao dịch", HttpStatus.CONFLICT);
        }
 
        if (bt.getAmount().compareTo(invoice.getTotalAmount()) != 0) {
            if (!Boolean.TRUE.equals(request.acceptAmountMismatch())) {
                throw new AppException("AMOUNT_MISMATCH", "Số tiền giao dịch không khớp tổng tiền hóa đơn", HttpStatus.CONFLICT);
            }
            if (request.note() == null || request.note().isBlank()) {
                throw new AppException("NOTE_REQUIRED", "Cần ghi chú lý do khi gán giao dịch lệch tiền", HttpStatus.BAD_REQUEST);
            }
        }
 
        if (invoice.getStatus() == InvoiceStatus.DRAFT) {
            try {
                invoiceService.confirmTransferForBankTransaction(invoice.getId(), userId);
            } catch (AppException ex) {
                bt.setStatus(BankTransactionStatus.NEEDS_REFUND);
                bt.setMatchedInvoice(invoice);
                bankTransactionRepository.save(bt);
                throw new InvoiceConfirmFailedException(ex.getMessage());
            }
        }
 
        bt.setMatchedInvoice(invoice);
        bt.setStatus(BankTransactionStatus.MATCHED);
    }

    private BankTransactionSummary toBankTransactionSummary(BankTransaction bt){
        return new BankTransactionSummary(
                bt.getId(),
                bt.getReferenceCode(),
                bt.getAccountNumber(),
                bt.getAmount(),
                bt.getContent(),
                bt.getPaymentCode(),
                bt.getBankTime(),
                bt.getStatus(),
                bt.getNote() == null ? null : bt.getNote(),
                bt.getMatchedInvoice() == null ? null : bt.getMatchedInvoice().getId()
            );
    }
}