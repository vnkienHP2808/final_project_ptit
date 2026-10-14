package com.smallbizmanager.backend.controller;

import java.util.List;

import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.dto.request.AttendanceImportConfirmRequest;
import com.smallbizmanager.backend.dto.request.AttendanceSaveRequest;
import com.smallbizmanager.backend.dto.response.ApiResponse;
import com.smallbizmanager.backend.dto.response.AttendanceAutoImportResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportPreviewResponse;
import com.smallbizmanager.backend.dto.response.AttendanceImportResultResponse;
import com.smallbizmanager.backend.dto.response.AttendanceTableResponse;
import com.smallbizmanager.backend.security.CustomUserDetails;
import com.smallbizmanager.backend.service.AttendanceInboxWatcher;
import com.smallbizmanager.backend.service.AttendanceService;

import jakarta.validation.Valid;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;

@RestController
@RequestMapping("/api/attendances")
@PreAuthorize("hasAnyRole('ADMIN', 'OWNER')")
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Validated
public class AttendanceController {

    AttendanceService attendanceService;

    AttendanceInboxWatcher attendanceInboxWatcher;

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

    @GetMapping("/template")
    public ResponseEntity<byte[]> downloadTemplate(@RequestParam(name = "month", required = false) String month) {
        byte[] content = attendanceService.buildTemplate(month);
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
                .data(attendanceService.previewImport(month, file))
                .build();
    }

    @PostMapping("/import-confirm")
    public ApiResponse<AttendanceImportResultResponse> confirmImport(
            @Valid @RequestBody AttendanceImportConfirmRequest request) {
        AttendanceImportResultResponse data = attendanceService.confirmImport(request);
        return ApiResponse.<AttendanceImportResultResponse>builder()
                .code(200)
                .message("Nhập %d dòng thành công, %d dòng lỗi"
                        .formatted(data.importedCount(), data.skippedCount()))
                .data(data)
                .build();
    }

    @PostMapping("/finalize")
    public ApiResponse<Void> finalizeMonth(
            @RequestParam(name = "month", required = false) String month,
            @AuthenticationPrincipal CustomUserDetails me) {
        attendanceService.finalizeMonth(month, me.getUserId());
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Chốt công thành công")
                .data(null)
                .build();
    }

    @PostMapping("/unlock")
    public ApiResponse<Void> unlockMonth(@RequestParam(name = "month", required = false) String month) {
        attendanceService.unlockMonth(month);
        return ApiResponse.<Void>builder()
                .code(200)
                .message("Mở khóa bảng công thành công")
                .data(null)
                .build();
    }

    @PostMapping("/auto-import")
    public ApiResponse<List<AttendanceAutoImportResponse>> triggerAutoImport() {
        List<AttendanceAutoImportResponse> data = attendanceInboxWatcher.scanNow();
        return ApiResponse.<List<AttendanceAutoImportResponse>>builder()
                .code(200)
                .message("Quét xong %d file trong inbox".formatted(data.size()))
                .data(data)
                .build();
    }

    @PostMapping(value = "/raw-preview", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ApiResponse<AttendanceImportPreviewResponse> previewRaw(
            @RequestParam(name = "month", required = false) String month,
            @RequestParam(name = "file") MultipartFile file) {
        return ApiResponse.<AttendanceImportPreviewResponse>builder()
                .code(200)
                .message("Đọc log quẹt thẻ thành công")
                .data(attendanceService.previewRaw(month, file))
                .build();
    }
}
