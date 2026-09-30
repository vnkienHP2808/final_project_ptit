package com.smallbizmanager.backend.service;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;

import com.smallbizmanager.backend.entity.Attachment;
import com.smallbizmanager.backend.enums.FileType;
import com.smallbizmanager.backend.exception.AppException;
import com.smallbizmanager.backend.repository.AttachmentRepository;
import com.smallbizmanager.backend.repository.UserRepository;
import com.smallbizmanager.backend.config.MinioConfig;

import io.minio.GetPresignedObjectUrlArgs;
import io.minio.MinioClient;
import io.minio.PutObjectArgs;
import io.minio.http.Method;
import lombok.AccessLevel;
import lombok.RequiredArgsConstructor;
import lombok.experimental.FieldDefaults;
import lombok.experimental.NonFinal;
import lombok.extern.slf4j.Slf4j;

@Service
@FieldDefaults(level = AccessLevel.PRIVATE, makeFinal = true)
@RequiredArgsConstructor
@Slf4j
public class AttachmentService {

    MinioClient minioClient;
    AttachmentRepository attachmentRepository;
    UserRepository userRepository;
    MinioConfig minioConfig;

    @Qualifier("minioPresignClient")
    MinioClient minioPresignClient;

    @Value("${minio.bucket}")
    @NonFinal 
    String bucket;

    // giới hạn file đính kèm (PDF/JPG/PNG, tối đa 5MB)
    static long MAX_FILE_SIZE = 5 * 1024 * 1024;

    @Transactional
    public Attachment upload(MultipartFile file, String entityType, Long entityId, Long uploaderId) {
        validate(file);
        minioConfig.ensureBucket(minioClient);

        String extension = getExtension(file.getOriginalFilename());
        String fileKey = entityType.toLowerCase() + "/" + entityId + "/"
                + UUID.randomUUID() + (extension.isEmpty() ? "" : "." + extension);

        try {
            minioClient.putObject(
                    PutObjectArgs.builder()
                            .bucket(bucket)
                            .object(fileKey)
                            .stream(file.getInputStream(), file.getSize(), -1)
                            .contentType(file.getContentType())
                            .build());
        } catch (Exception ex) {
            log.error("Upload MinIO thất bại ({}): {}", fileKey, ex.getMessage());
            throw new AppException("FILE_UPLOAD_FAILED",
                    "Tải file lên thất bại, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
        }

        Attachment attachment = new Attachment();
        attachment.setEntityType(entityType);
        attachment.setEntityId(entityId);
        attachment.setFileKey(fileKey);
        attachment.setFileName(file.getOriginalFilename());
        attachment.setFileType(file.getContentType() != null && file.getContentType().startsWith("image/")
                ? FileType.IMAGE
                : FileType.DOCUMENT);
        attachment.setFileSize(file.getSize());
        attachment.setIsPrimary(true);
        attachment.setUploadedBy(userRepository.getReferenceById(uploaderId));
        return attachmentRepository.save(attachment);
    }


    @Transactional
    public void demoteOthers(String entityType, Long entityId, Long keepId) {
        attachmentRepository.findByEntityTypeAndEntityId(entityType, entityId).stream()
                .filter(attachment -> !attachment.getId().equals(keepId))
                .filter(Attachment::getIsPrimary)
                .forEach(attachment -> attachment.setIsPrimary(false));
    }

    // lấy fileKey của file chính hiện tại (null nếu chưa có)
    @Transactional(readOnly = true)
    public String primaryFileKey(String entityType, Long entityId) {
        return attachmentRepository.findByEntityTypeAndEntityId(entityType, entityId).stream()
                .filter(attachment -> Boolean.TRUE.equals(attachment.getIsPrimary()))
                .map(Attachment::getFileKey)
                .findFirst()
                .orElse(null);
    }

    // link xem/tải có thời hạn 7 ngày
    public String presignedUrl(String fileKey) {
        try {
            return minioPresignClient.getPresignedObjectUrl(
                    GetPresignedObjectUrlArgs.builder()
                            .method(Method.GET)
                            .bucket(bucket)
                            .object(fileKey)
                            .expiry(7, TimeUnit.DAYS)
                            .build());
        } catch (Exception ex) {
            log.error("Tạo presigned URL thất bại ({}): {}", fileKey, ex.getMessage());
            throw new AppException("FILE_URL_FAILED","Không tạo được link xem file", HttpStatus.INTERNAL_SERVER_ERROR);
        }
    }

    private void validate(MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new AppException("FILE_EMPTY", "File đính kèm rỗng", HttpStatus.BAD_REQUEST);
        }
        if (file.getSize() > MAX_FILE_SIZE) {
            throw new AppException("FILE_TOO_LARGE",
                    "Kích thước tệp không được vượt quá 5MB", HttpStatus.BAD_REQUEST);
        }
        String contentType = file.getContentType();
        boolean allowed = contentType != null && (
                contentType.equals("application/pdf")
                        || contentType.equals("image/jpeg")
                        || contentType.equals("image/png"));
        if (!allowed) {
            throw new AppException("FILE_TYPE_INVALID",
                    "Chỉ chấp nhận tệp PDF, JPG, PNG", HttpStatus.BAD_REQUEST);
        }
    }

    private String getExtension(String filename) {
        if (filename == null || !filename.contains(".")) {
            return "";
        }
        return filename.substring(filename.lastIndexOf('.') + 1);
    }
}
