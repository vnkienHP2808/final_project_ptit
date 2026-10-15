package com.smallbizmanager.backend.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.LocalTime;
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import com.smallbizmanager.backend.dto.request.WorkShiftRequest;
import com.smallbizmanager.backend.entity.WorkShift;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.EmployeeRepository;
import com.smallbizmanager.backend.repository.WorkShiftRepository;

@ExtendWith(MockitoExtension.class)
class WorkShiftServiceTest {

    @Mock
    WorkShiftRepository workShiftRepository;
    @Mock
    EmployeeRepository employeeRepository;

    @InjectMocks
    WorkShiftService workShiftService;

    private WorkShiftRequest validRequest() {
        return new WorkShiftRequest("Hanh chinh",
                LocalTime.of(8, 0), LocalTime.of(17, 30),
                LocalTime.of(12, 0), LocalTime.of(13, 0),
                new BigDecimal("7.5"), new BigDecimal("4"),
                10, 30, true);
    }

    private WorkShift existingShift() {
        WorkShift s = new WorkShift();
        s.setId(1L);
        s.setName("Hanh chinh");
        s.setWorkStart(LocalTime.of(8, 0));
        s.setWorkEnd(LocalTime.of(17, 30));
        s.setStandardHours(new BigDecimal("7.5"));
        s.setHalfDayHours(new BigDecimal("4"));
        s.setDefaultShift(true);
        return s;
    }

    @Test
    void create_caQuaDem_duocChapNhan() {
        // Ca 22:00–06:00 là ca qua đêm hợp lệ (không còn bị chặn)
        when(workShiftRepository.save(any(WorkShift.class))).thenAnswer(i -> i.getArgument(0));
        when(employeeRepository.countByShift_IdAndIsDeletedFalse(any())).thenReturn(0L);
        WorkShiftRequest req = new WorkShiftRequest("Ca dem",
                LocalTime.of(22, 0), LocalTime.of(6, 0),
                null, null, new BigDecimal("8"), new BigDecimal("4"), 10, 30, false);
        var resp = workShiftService.create(req);
        assertEquals(LocalTime.of(22, 0), resp.workStart());
        assertEquals(LocalTime.of(6, 0), resp.workEnd());
    }

    @Test
    void create_gioKetThucTrungBatDau_baoLoi() {
        WorkShiftRequest req = new WorkShiftRequest("Ca loi",
                LocalTime.of(8, 0), LocalTime.of(8, 0),
                null, null, new BigDecimal("7.5"), new BigDecimal("4"), 10, 30, false);
        AppException e = assertThrows(AppException.class, () -> workShiftService.create(req));
        assertEquals("INVALID_SHIFT_TIME", e.getCode());
    }

    @Test
    void create_thieuNuaGioNghi_baoLoi() {
        WorkShiftRequest req = new WorkShiftRequest("Ca le",
                LocalTime.of(8, 0), LocalTime.of(17, 30),
                LocalTime.of(12, 0), null, new BigDecimal("7.5"), new BigDecimal("4"), 10, 30, false);
        AppException e = assertThrows(AppException.class, () -> workShiftService.create(req));
        assertEquals("INVALID_LUNCH_TIME", e.getCode());
    }

    @Test
    void create_caDauTien_tuThanhMacDinh() {
        when(workShiftRepository.findByDefaultShiftTrue()).thenReturn(Optional.empty());
        when(workShiftRepository.save(any(WorkShift.class))).thenAnswer(i -> i.getArgument(0));
        when(employeeRepository.countByShift_IdAndIsDeletedFalse(any())).thenReturn(0L);
        var resp = workShiftService.create(validRequest());
        assertTrue(resp.isDefault());
    }

    @Test
    void update_caKhongTonTai_baoLoi() {
        when(workShiftRepository.findById(99L)).thenReturn(Optional.empty());
        AppException e = assertThrows(AppException.class, () -> workShiftService.update(99L, validRequest()));
        assertEquals("SHIFT_NOT_FOUND", e.getCode());
    }

    @Test
    void delete_caMacDinh_baoLoi() {
        when(workShiftRepository.findById(1L)).thenReturn(Optional.of(existingShift()));
        AppException e = assertThrows(AppException.class, () -> workShiftService.delete(1L));
        assertEquals("CANNOT_DELETE_DEFAULT", e.getCode());
    }

    @Test
    void delete_caDangDung_baoLoi() {
        WorkShift s = existingShift();
        s.setDefaultShift(false);
        when(workShiftRepository.findById(1L)).thenReturn(Optional.of(s));
        when(employeeRepository.countByShift_IdAndIsDeletedFalse(1L)).thenReturn(3L);
        AppException e = assertThrows(AppException.class, () -> workShiftService.delete(1L));
        assertEquals("SHIFT_IN_USE", e.getCode());
    }

    @Test
    void list_traKemSoLuongNV() {
        WorkShift s = existingShift();
        when(workShiftRepository.findAll()).thenReturn(List.of(s));
        when(employeeRepository.countByShift_IdAndIsDeletedFalse(1L)).thenReturn(5L);
        var list = workShiftService.list();
        assertEquals(1, list.size());
        assertEquals(5L, list.get(0).employeeCount());
    }
}
