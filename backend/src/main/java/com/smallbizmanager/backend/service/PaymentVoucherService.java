package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.PaymentVoucherRequest;
import com.smallbizmanager.backend.dto.response.PaymentVoucherResponse;
import com.smallbizmanager.backend.dto.response.PayrollLiabilityResponse;
import com.smallbizmanager.backend.entity.PaymentVoucher;
import com.smallbizmanager.backend.entity.Payroll;
import com.smallbizmanager.backend.enums.PaymentMethod;
import com.smallbizmanager.backend.enums.PayrollStatus;
import com.smallbizmanager.backend.enums.RunType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.PaymentVoucherRepository;
import com.smallbizmanager.backend.repository.PayrollRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

// Phiếu chi trả lương + công nợ kỳ: phải trả 334 — đã chi — còn lại
@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class PaymentVoucherService {

    PaymentVoucherRepository paymentVoucherRepository;
    PayrollRepository payrollRepository;

    @Transactional
    public PaymentVoucherResponse create(PaymentVoucherRequest request) {
        YearMonth month = parseMonth(request.period());
        BigDecimal remaining = remainingOf(month.toString());
        if (request.amount().compareTo(remaining) > 0) {
            throw new AppException("VOUCHER_OVER_REMAINING",
                    "Số chi %sđ vượt số còn phải trả %sđ của kỳ %s".formatted(
                            vnd(request.amount()).toPlainString(),
                            vnd(remaining).toPlainString(), month),
                    HttpStatus.BAD_REQUEST);
        }
        PaymentVoucher voucher = new PaymentVoucher();
        voucher.setPeriod(month.toString());
        voucher.setAmount(request.amount());
        voucher.setMethod(request.method() == null ? PaymentMethod.BANK_TRANSFER : request.method());
        LocalDate paidDate = request.paidDate() == null ? LocalDate.now() : request.paidDate();
        if (paidDate.isAfter(LocalDate.now())) {
            throw new AppException("INVALID_PAID_DATE",
                    "Ngày chi không được sau hôm nay", HttpStatus.BAD_REQUEST);
        }
        voucher.setPaidDate(paidDate);
        voucher.setNote(request.note());
        return toResponse(paymentVoucherRepository.save(voucher));
    }

    @Transactional(readOnly = true)
    public List<PaymentVoucherResponse> listByPeriod(String period) {
        YearMonth month = parseMonth(period);
        return paymentVoucherRepository.findByPeriodOrderByPaidDateAscIdAsc(month.toString())
                .stream().map(this::toResponse).toList();
    }

    @Transactional
    public void delete(Long id) {
        if (!paymentVoucherRepository.existsById(id)) {
            throw new AppException("VOUCHER_NOT_FOUND",
                    "Không tìm thấy phiếu chi", HttpStatus.NOT_FOUND);
        }
        paymentVoucherRepository.deleteById(id);
    }

    // Công nợ kỳ lương chính thức: tổng thực nhận các dòng đã chốt — đã chi — còn lại
    @Transactional(readOnly = true)
    public PayrollLiabilityResponse liability(String period) {
        YearMonth month = parseMonth(period);
        List<Payroll> rows = payrollRepository.findByPeriodAndRunTypeOrderById(
                month.toString(), RunType.OFFICIAL);
        BigDecimal gross = BigDecimal.ZERO;
        BigDecimal insuranceEmp = BigDecimal.ZERO;
        BigDecimal insuranceEr = BigDecimal.ZERO;
        BigDecimal pit = BigDecimal.ZERO;
        BigDecimal advance = BigDecimal.ZERO;
        BigDecimal net = BigDecimal.ZERO;
        boolean anyFinal = false;
        for (Payroll payroll : rows) {
            gross = gross.add(orZero(payroll.getAttendanceSalary()))
                    .add(orZero(payroll.getOtAmount()))
                    .add(orZero(payroll.getHolidayAmount()))
                    .add(orZero(payroll.getWeekendAmount()))
                    .add(orZero(payroll.getNightAmount()))
                    .add(orZero(payroll.getStoppageAmount()))
                    .add(orZero(payroll.getBonusAmount()))
                    .add(orZero(payroll.getKpiAmount()))
                    .add(orZero(payroll.getCustomAmount()))
                    .add(orZero(payroll.getAllowance()));
            insuranceEmp = insuranceEmp.add(orZero(payroll.getInsuranceDeduction()));
            insuranceEr = insuranceEr.add(orZero(payroll.getEmployerInsurance()));
            advance = advance.add(orZero(payroll.getAdvanceAmount()));
            if (payroll.getStatus() == PayrollStatus.APPROVED
                    || payroll.getStatus() == PayrollStatus.PAID) {
                anyFinal = true;
                net = net.add(orZero(payroll.getNetSalary()));
                BigDecimal rowPit = orZero(payroll.getAttendanceSalary())
                        .add(orZero(payroll.getOtAmount()))
                        .add(orZero(payroll.getHolidayAmount()))
                        .add(orZero(payroll.getWeekendAmount()))
                        .add(orZero(payroll.getNightAmount()))
                        .add(orZero(payroll.getStoppageAmount()))
                        .add(orZero(payroll.getBonusAmount()))
                        .add(orZero(payroll.getKpiAmount()))
                        .add(orZero(payroll.getCustomAmount()))
                        .add(orZero(payroll.getAllowance()))
                        .subtract(orZero(payroll.getInsuranceDeduction()))
                        .subtract(orZero(payroll.getOtherDeduction()))
                        .subtract(orZero(payroll.getAdvanceAmount()))
                        .subtract(orZero(payroll.getNetSalary()));
                pit = pit.add(rowPit.max(BigDecimal.ZERO));
            }
        }
        if (rows.isEmpty()) {
            throw new AppException("PAYROLL_NOT_FOUND",
                    "Chưa có bảng lương kỳ này, hãy tính lương trước", HttpStatus.NOT_FOUND);
        }
        BigDecimal paid = orZero(paymentVoucherRepository.sumPaidByPeriod(month.toString()));
        BigDecimal remaining = vnd(net).subtract(paid);
        String status = !anyFinal ? "DRAFT"
                : remaining.signum() <= 0 ? "PAID_OFF" : "PARTIAL";
        return new PayrollLiabilityResponse(
                month.toString(), vnd(gross), vnd(insuranceEmp), vnd(insuranceEr),
                vnd(pit), vnd(advance), vnd(net), vnd(paid), remaining.max(BigDecimal.ZERO), status);
    }

    private BigDecimal remainingOf(String period) {
        try {
            PayrollLiabilityResponse summary = liability(period);
            return summary.remaining();
        } catch (AppException ex) {
            if ("PAYROLL_NOT_FOUND".equals(ex.getCode())) {
                return BigDecimal.ZERO;
            }
            throw ex;
        }
    }

    private PaymentVoucherResponse toResponse(PaymentVoucher voucher) {
        return new PaymentVoucherResponse(
                voucher.getId(),
                voucher.getPeriod(),
                orZero(voucher.getAmount()).setScale(0, RoundingMode.HALF_UP),
                voucher.getMethod(),
                voucher.getPaidDate(),
                voucher.getNote());
    }

    private YearMonth parseMonth(String monthParam) {
        if (monthParam == null || monthParam.isBlank()) {
            throw new AppException("MONTH_REQUIRED", "Vui lòng chọn kỳ", HttpStatus.BAD_REQUEST);
        }
        try {
            return YearMonth.parse(monthParam.trim());
        } catch (DateTimeParseException e) {
            throw new AppException("INVALID_MONTH",
                    "Kỳ phải có định dạng yyyy-MM (ví dụ 2026-09)", HttpStatus.BAD_REQUEST);
        }
    }

    private BigDecimal orZero(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }

    private BigDecimal vnd(BigDecimal value) {
        return (value == null ? BigDecimal.ZERO : value).setScale(0, RoundingMode.HALF_UP);
    }
}
