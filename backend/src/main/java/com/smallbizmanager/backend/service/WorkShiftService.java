package com.smallbizmanager.backend.service;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.smallbizmanager.backend.dto.request.WorkShiftRequest;
import com.smallbizmanager.backend.dto.response.WorkShiftResponse;
import com.smallbizmanager.backend.entity.WorkShift;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;

import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
public class WorkShiftService {

    WorkShiftRepository workShiftRepository;
    EmployeeRepository employeeRepository;

    @Transactional(readOnly = true)
    public List<WorkShiftResponse> list() {
        return workShiftRepository.findAll().stream()
                .sorted((a, b) -> a.getId().compareTo(b.getId()))
                .map(this::toResponse)
                .toList();
    }

    @Transactional
    public WorkShiftResponse create(WorkShiftRequest request) {
        WorkShift shift = new WorkShift();
        apply(request, shift, true);
        return toResponse(workShiftRepository.save(shift));
    }

    @Transactional
    public WorkShiftResponse update(Long id, WorkShiftRequest request) {
        WorkShift shift = workShiftRepository.findById(id)
                .orElseThrow(() -> new AppException("SHIFT_NOT_FOUND", "Không tìm thấy ca làm việc",
                        HttpStatus.NOT_FOUND));
        apply(request, shift, false);
        return toResponse(workShiftRepository.save(shift));
    }

    @Transactional
    public void delete(Long id) {
        WorkShift shift = workShiftRepository.findById(id)
                .orElseThrow(() -> new AppException("SHIFT_NOT_FOUND", "Không tìm thấy ca làm việc",
                        HttpStatus.NOT_FOUND));
        if (shift.isDefaultShift()) {
            throw new AppException("CANNOT_DELETE_DEFAULT", "Không được xóa ca mặc định",
                    HttpStatus.CONFLICT);
        }
        if (employeeRepository.countByShift_IdAndIsDeletedFalse(id) > 0) {
            throw new AppException("SHIFT_IN_USE", "Ca đang gán cho nhân viên, không được xóa",
                    HttpStatus.CONFLICT);
        }
        workShiftRepository.delete(shift);
    }

    private void apply(WorkShiftRequest request, WorkShift shift, boolean isCreate) {
        if (request.name() != null) {
            shift.setName(request.name().trim());
        }
        if (request.workStart() != null) {
            shift.setWorkStart(request.workStart());
        }
        if (request.workEnd() != null) {
            shift.setWorkEnd(request.workEnd());
        }
        if (isCreate || request.lunchStart() != null) {
            shift.setLunchStart(request.lunchStart());
        }
        if (isCreate || request.lunchEnd() != null) {
            shift.setLunchEnd(request.lunchEnd());
        }
        if (request.standardHours() != null) {
            shift.setStandardHours(request.standardHours());
        }
        if (request.halfDayHours() != null) {
            shift.setHalfDayHours(request.halfDayHours());
        }
        if (request.graceLateMinutes() != null) {
            shift.setGraceLateMinutes(request.graceLateMinutes());
        }
        if (request.otMinMinutes() != null) {
            shift.setOtMinMinutes(request.otMinMinutes());
        }
        if (shift.getWorkStart() != null && shift.getWorkEnd() != null
                && shift.getWorkEnd().equals(shift.getWorkStart())) {
            throw new AppException("INVALID_SHIFT_TIME", "Giờ kết thúc ca không được trùng giờ bắt đầu",
                    HttpStatus.BAD_REQUEST);
        }
        boolean lunchHalf = (shift.getLunchStart() == null) != (shift.getLunchEnd() == null);
        if (lunchHalf || (shift.getLunchStart() != null
                && !shift.getLunchEnd().isAfter(shift.getLunchStart()))) {
            throw new AppException("INVALID_LUNCH_TIME",
                    "Giờ nghỉ trưa không hợp lệ (cần đủ bắt đầu/kết thúc, kết thúc sau bắt đầu)",
                    HttpStatus.BAD_REQUEST);
        }
        if (shift.getStandardHours() == null) {
            shift.setStandardHours(new BigDecimal("7.5"));
        }
        if (shift.getHalfDayHours() == null) {
            shift.setHalfDayHours(new BigDecimal("4"));
        }
        if (request.isDefault() != null && request.isDefault()) {
            workShiftRepository.findByDefaultShiftTrue().ifPresent(current -> {
                if (!current.getId().equals(shift.getId())) {
                    current.setDefaultShift(false);
                    workShiftRepository.save(current);
                }
            });
            shift.setDefaultShift(true);
        } else if (isCreate && !workShiftRepository.existsByDefaultShiftTrue()) {
            shift.setDefaultShift(true);
        }
    }

    private WorkShiftResponse toResponse(WorkShift shift) {
        return new WorkShiftResponse(
                shift.getId(),
                shift.getName(),
                shift.getWorkStart(),
                shift.getWorkEnd(),
                shift.getLunchStart(),
                shift.getLunchEnd(),
                shift.getStandardHours(),
                shift.getHalfDayHours(),
                shift.getGraceLateMinutes(),
                shift.getOtMinMinutes(),
                shift.isDefaultShift(),
                employeeRepository.countByShift_IdAndIsDeletedFalse(shift.getId()));
    }
}
