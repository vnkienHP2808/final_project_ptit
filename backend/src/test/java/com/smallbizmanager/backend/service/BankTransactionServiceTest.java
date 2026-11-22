package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.Arrays;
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
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.exception.InvoiceConfirmFailedException;
import com.smallbizmanager.backend.repository.BankTransactionRepository;
import com.smallbizmanager.backend.repository.InvoiceRepository;

/**
 * Gán tay giao dịch ngân hàng vào đơn nháp: xác nhận đơn lỗi thì giao dịch phải ở lại NEEDS_REFUND
 * (trước đây trạng thái này bị rollback cùng lỗi trả về).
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
        invoice.setStatus(InvoiceStatus.DRAFT);
        invoice.setTotalAmount(new BigDecimal("50000"));
        lenient().when(bankTransactionRepository.findByIdForUpdate(5L)).thenReturn(Optional.of(bt));
        lenient().when(invoiceRepository.findById(9L)).thenReturn(Optional.of(invoice));
    }

    ResolveBankTransactionRequest assign(String note) {
        return new ResolveBankTransactionRequest(BankTransactionResolveAction.ASSIGN_INVOICE, 9L, null, note);
    }

    @Test
    void aFailedConfirmationLeavesTheTransactionNeedingARefundAndReportsTheReason() {
        when(invoiceService.confirmTransferForBankTransaction(9L, 3L))
                .thenThrow(new AppException("INVOICE_EXPIRED", "QR đã hết hạn", HttpStatus.BAD_REQUEST));

        InvoiceConfirmFailedException ex = assertThrows(InvoiceConfirmFailedException.class,
                () -> service.resolveBankTransaction(5L, assign("khách chuyển muộn"), 3L));

        assertEquals("INVOICE_CONFIRM_FAILED", ex.getCode());
        assertEquals(HttpStatus.CONFLICT, ex.getStatus());
        assertTrue(ex.getMessage().contains("QR đã hết hạn"));
        assertEquals(BankTransactionStatus.NEEDS_REFUND, bt.getStatus());
        assertSame(invoice, bt.getMatchedInvoice());
        assertEquals("khách chuyển muộn", bt.getNote());
        verify(bankTransactionRepository).save(bt);
        verify(invoiceService, never()).confirmInvoiceTransfer(anyLong(), anyLong());
    }

    @Test
    void aSuccessfulConfirmationMatchesTheTransaction() {
        service.resolveBankTransaction(5L, assign(null), 3L);

        verify(invoiceService).confirmTransferForBankTransaction(9L, 3L);
        assertEquals(BankTransactionStatus.MATCHED, bt.getStatus());
        assertSame(invoice, bt.getMatchedInvoice());
    }

    // Hai điều kiện để NEEDS_REFUND không bị rollback: xác nhận đơn chạy giao dịch riêng (lỗi của nó không đánh dấu
    // rollback-only giao dịch ngoài) và lỗi báo về không làm giao dịch ngoài rollback.
    @Test
    void theConfirmationRunsInItsOwnTransactionAndTheReportedFailureDoesNotRollBack() throws Exception {
        Transactional inner = InvoiceService.class
                .getMethod("confirmTransferForBankTransaction", Long.class, Long.class)
                .getAnnotation(Transactional.class);
        assertEquals(Propagation.REQUIRES_NEW, inner.propagation());

        Transactional outer = BankTransactionService.class
                .getMethod("resolveBankTransaction", Long.class, ResolveBankTransactionRequest.class, Long.class)
                .getAnnotation(Transactional.class);
        assertTrue(Arrays.asList(outer.noRollbackFor()).contains(InvoiceConfirmFailedException.class));
    }
}
