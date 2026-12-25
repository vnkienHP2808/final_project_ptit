package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.ResolveBankTransactionRequest;
import com.smallbizmanager.backend.entity.BankTransaction;
import com.smallbizmanager.backend.entity.Invoice;
import com.smallbizmanager.backend.enums.BankTransactionResolveAction;
import com.smallbizmanager.backend.enums.BankTransactionStatus;
import com.smallbizmanager.backend.enums.InvoiceStatus;
import com.smallbizmanager.backend.enums.InvoiceType;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.BankTransactionRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;

/**
 * Gán tay giao dịch ngân hàng vào đơn nháp: xác nhận đơn chạy chung transaction với việc gán;
 * nếu xác nhận lỗi thì rollback toàn bộ và giao dịch không bị đánh dấu MATCHED.
 */
@ExtendWith(MockitoExtension.class)
class BankTransactionServiceTest {

    @Mock
    BankTransactionRepository bankTransactionRepository;
    @Mock
    InvoiceRepository invoiceRepository;
    @Mock
    InvoiceService invoiceService;

    BankTransactionService service;
    BankTransaction bt;
    Invoice invoice;

    @BeforeEach
    void setUp() {
        service = new BankTransactionService(bankTransactionRepository, invoiceRepository, invoiceService);
        bt = new BankTransaction();
        bt.setId(5L);
        bt.setAmount(new BigDecimal("50000"));
        bt.setStatus(BankTransactionStatus.UNMATCHED);
        invoice = new Invoice();
        invoice.setId(9L);
        invoice.setType(InvoiceType.SALE);
        invoice.setPaymentMethod(PaymentMethod.TRANSFER);
        invoice.setStatus(InvoiceStatus.DRAFT);
        invoice.setTotalAmount(new BigDecimal("50000"));
        lenient().when(bankTransactionRepository.findByIdForUpdate(5L)).thenReturn(Optional.of(bt));
        lenient().when(invoiceRepository.findByIdForUpdate(9L)).thenReturn(Optional.of(invoice));
    }

    ResolveBankTransactionRequest assign(String note) {
        return new ResolveBankTransactionRequest(BankTransactionResolveAction.ASSIGN_INVOICE, 9L, null, note);
    }

    @Test
    void aFailedConfirmationPropagatesAndLeavesTheTransactionUnmatched() {
        AppException failure = new AppException("UNEXPECTED", "Xác nhận thất bại", HttpStatus.CONFLICT);
        when(invoiceService.confirmTransferForBankTransaction(9L, 3L))
                .thenThrow(failure);

        AppException ex = assertThrows(AppException.class,
                () -> service.resolveBankTransaction(5L, assign("khách chuyển muộn"), 3L));

        assertSame(failure, ex);
        assertEquals(BankTransactionStatus.UNMATCHED, bt.getStatus());
        assertNull(bt.getMatchedInvoice());
        verify(bankTransactionRepository, never()).save(bt);
    }

    @Test
    void aSuccessfulConfirmationMatchesTheTransaction() {
        service.resolveBankTransaction(5L, assign(null), 3L);

        verify(invoiceService).confirmTransferForBankTransaction(9L, 3L);
        assertEquals(BankTransactionStatus.MATCHED, bt.getStatus());
        assertSame(invoice, bt.getMatchedInvoice());
    }

    // Xác nhận đơn phải tham gia transaction hiện tại (không mở transaction riêng khóa lại hóa đơn
    // đang bị transaction ngoài khóa) và resolve không cần noRollbackFor nữa.
    @Test
    void confirmationJoinsTheOuterTransactionAndResolveRollsBackOnFailure() throws Exception {
        Transactional inner = InvoiceService.class
                .getMethod("confirmTransferForBankTransaction", Long.class, Long.class)
                .getAnnotation(Transactional.class);
        assertEquals(Propagation.REQUIRED, inner.propagation());

        Transactional outer = BankTransactionService.class
                .getMethod("resolveBankTransaction", Long.class, ResolveBankTransactionRequest.class, Long.class)
                .getAnnotation(Transactional.class);
        assertEquals(0, outer.noRollbackFor().length);
        assertEquals(0, outer.rollbackFor().length);
    }
}
