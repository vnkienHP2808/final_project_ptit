package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceHolidayRequest;
import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.request.AttendanceStandardDaysRequest;
import com.smallbizmanager.backend.dto.request.AttendanceWeeklyRestRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.AttendanceHolidayResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportResultResponse;
import com.smallbizmanager.backend.dto.response.AttendanceTableResponse;
import com.smallbizmanager.backend.service.AttendanceImportService;
import com.smallbizmanager.backend.service.AttendanceService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/attendances")
@PreAuthorize("hasAnyRole('OWNER', 'ACCOUNTANT')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class AttendanceController {

    AttendanceService attendanceService;
    AttendanceImportService attendanceImportService;

    @GetMapping("")
    public ApiResponse<AttendanceTableResponse> getTable(@RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<AttendanceTableResponse>builder()
                .code(200)
                .message("Lấy bảng chấm công thành công")
                .data(attendanceService.getTable(month))
                .build();
    }

    @PutMapping("")
    public ApiResponse<AttendanceTableResponse> saveManual(@Valid @RequestBody AttendanceSaveRequest request) {
        return ApiResponse.<AttendanceTableResponse>builder()
                .code(200)
                .message("Lưu chấm công thành công")
                .data(attendanceService.saveManual(request))
                .build();
    }

    @PutMapping("/standard-days")
    public ApiResponse<AttendanceTableResponse> updateStandardDays(
            @Valid @RequestBody AttendanceStandardDaysRequest request) {
        return ApiResponse.<AttendanceTableResponse>builder()
                .code(200)
                .message("Cập nhật ngày công chuẩn thành công")
                .data(attendanceService.updateStandardDays(request))
                .build();
    }

    // cấu hình thứ nghỉ hằng tuần cố định của công ty (Điều 111 BLLĐ 2019)
    @PutMapping("/weekly-rest")
    public ApiResponse<AttendanceTableResponse> updateWeeklyRest(
            @RequestParam(name = "month", required = false) String month,
            @Valid @RequestBody AttendanceWeeklyRestRequest request) {
        return ApiResponse.<AttendanceTableResponse>builder()
                .code(200)
                .message("Cập nhật lịch nghỉ hằng tuần thành công")
                .data(attendanceService.updateWeeklyRest(request, month))
                .build();
    }

    // tick ngày lễ/Tết của tháng, lễ vẫn được tính công hưởng nguyên lương (Điều 112 BLLĐ 2019)
    @PutMapping("/holidays")
    public ApiResponse<AttendanceTableResponse> updateHolidays(
            @Valid @RequestBody AttendanceHolidayRequest request) {
        return ApiResponse.<AttendanceTableResponse>builder()
                .code(200)
                .message("Cập nhật ngày lễ thành công")
                .data(attendanceService.updateHolidays(request))
                .build();
    }

    // gợi ý ngày lễ theo luật VN (dương lịch + Tết/Giỗ Tổ âm lịch) để FE tick nhanh;
    // ngày nghỉ bù do Chính phủ công bố từng năm nên người dùng vẫn sửa lại được
    @GetMapping("/holiday-suggestions")
    public ApiResponse<List<AttendanceHolidayResponse>> suggestHolidays(
            @RequestParam(name = "month", required = false) String month) {
        return ApiResponse.<List<AttendanceHolidayResponse>>builder()
                .code(200)
                .message("Lấy gợi ý ngày lễ thành công")
                .data(attendanceService.suggestHolidays(month))
                .build();
    }

    @GetMapping("/template")
    public ResponseEntity<byte[]> downloadTemplate(@RequestParam(name = "month", required = false) String month) {
        byte[] content = attendanceImportService.buildTemplate(month);
        return ResponseEntity.ok()
                .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                        .filename("cham-cong-%s.xlsx".formatted(month)).build().toString())
                .contentType(MediaType.parseMediaType(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
                .body(content);
    }

    @PostMapping(value = "/import-preview", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<AttendanceImportPreviewResponse> previewImport(
            @RequestParam(name = "month", required = false) String month,
            @RequestParam(name = "file") MultipartFile file) {
        return ApiResponse.<AttendanceImportPreviewResponse>builder()
                .code(200)
                .message("Đọc file Excel thành công")
                .data(attendanceImportService.previewImport(month, file))
                .build();
    }

    @PostMapping("/import-confirm")
    public ApiResponse<AttendanceImportResultResponse> confirmImport(
            @Valid @RequestBody AttendanceImportConfirmRequest request) {
        AttendanceImportResultResponse data = attendanceImportService.confirmImport(request);
        return ApiResponse.<AttendanceImportResultResponse>builder()
                .code(200)
                .message("Nhập %d dòng thành công, %d dòng lỗi"
                        .formatted(data.importedCount(), data.skippedCount()))
                .data(data)
                .build();
    }
}
