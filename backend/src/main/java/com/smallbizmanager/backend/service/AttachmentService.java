package com.smallbizmanager.backend.service;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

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
import io.minio.RemoveObjectArgs;
import io.minio.RemoveObjectsArgs;
import io.minio.Result;
import io.minio.http.Method;
import io.minio.messages.DeleteError;
import io.minio.messages.DeleteObject;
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
    public Attachment upload(MultipartFile file, String entityType, Long entityId, Long uploaderId, boolean primary, boolean imagesOnly) {
        validate(file, imagesOnly);
        Attachment attachment = putObject(file, entityType, entityId, uploaderId);
        attachment.setFileType(imagesOnly || (file.getContentType() != null && file.getContentType().startsWith("image/"))
                ? FileType.IMAGE
                : FileType.DOCUMENT);
        attachment.setIsPrimary(primary);
        return attachmentRepository.save(attachment);
    }

    @Transactional
    public void demoteOthers(String entityType, Long entityId, Long keepId) {
        attachmentRepository.findByEntityTypeAndEntityId(entityType, entityId).stream()
                .filter(attachment -> !attachment.getId().equals(keepId))
                .filter(Attachment::getIsPrimary)
                .forEach(attachment -> attachment.setIsPrimary(false));
    }

    @Transactional
    public Attachment markPrimary(String entityType, Long entityId, Long attachmentId) {
        Attachment attachment = attachmentRepository.findById(attachmentId)
                .orElseThrow(() -> new AppException("ATTACHMENT_NOT_FOUND", "Không tìm thấy ảnh", HttpStatus.NOT_FOUND));
        if (!entityType.equals(attachment.getEntityType()) || !entityId.equals(attachment.getEntityId())) {
            throw new AppException("ATTACHMENT_NOT_FOUND", "Không tìm thấy ảnh", HttpStatus.NOT_FOUND);
        }
        if (attachment.getFileType() != FileType.IMAGE) {
            throw new AppException("ATTACHMENT_NOT_IMAGE", "Chỉ đặt được ảnh làm đại diện", HttpStatus.BAD_REQUEST);
        }
        demoteOthers(entityType, entityId, attachmentId);
        attachment.setIsPrimary(true);
        return attachmentRepository.save(attachment);
    }

    // xóa ảnh: xóa file trên MinIO rồi xóa trong DB
    @Transactional
    public void deleteAttachment(String entityType, Long entityId, Long attachmentId) {
        Attachment attachment = attachmentRepository.findById(attachmentId)
                .orElseThrow(() -> new AppException("ATTACHMENT_NOT_FOUND", "Không tìm thấy ảnh", HttpStatus.NOT_FOUND));
        if (!entityType.equals(attachment.getEntityType()) || !entityId.equals(attachment.getEntityId())) {
            throw new AppException("ATTACHMENT_NOT_FOUND", "Không tìm thấy ảnh", HttpStatus.NOT_FOUND);
        }
        try {
            minioClient.removeObject(
                    RemoveObjectArgs.builder()
                            .bucket(bucket)
                            .object(attachment.getFileKey())
                            .build());
        } catch (Exception ex) {
            log.error("Xóa file MinIO thất bại ({}): {}", attachment.getFileKey(), ex.getMessage());
            throw new AppException("FILE_DELETE_FAILED", "Xóa file thất bại, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
        }
        attachmentRepository.delete(attachment);
    }

    // xóa hết ảnh cũ rồi upload ảnh mới làm đại diện
    @Transactional
    public Attachment replaceSinglePhoto(String entityType, Long entityId, MultipartFile photo, Long uploaderId) {
        List<Attachment> oldPhotos = attachmentRepository.findByEntityTypeAndEntityId(entityType, entityId);
        if (!oldPhotos.isEmpty()) {
            List<Long> failedIds = deleteAttachments(oldPhotos);
            if (!failedIds.isEmpty()) {
                throw new AppException("FILE_DELETE_FAILED", "Xóa ảnh cũ thất bại, vui lòng thử lại: " + failedIds, HttpStatus.INTERNAL_SERVER_ERROR);
            }
        }
        return upload(photo, entityType, entityId, uploaderId, true, true);
    }

    @Transactional
    public List<Long> deleteAttachments(List<Attachment> attachments) {
        if (attachments == null || attachments.isEmpty()) {
            return List.of();
        }
        Map<String, Long> idByKey = attachments.stream()
                .collect(Collectors.toMap(
                    Attachment::getFileKey, 
                    Attachment::getId, 
                    (first, second) -> first
                ));

        List<Long> failedIds = new ArrayList<>();
        
        // MinIO chỉ trả về kq của cái nào bị xóa lỗi thôi nhé
        try {
            List<DeleteObject> objects = idByKey.keySet().stream()
                    .map(DeleteObject::new)
                    .toList();
            Iterable<Result<DeleteError>> results = minioClient.removeObjects(
                    RemoveObjectsArgs.builder()
                            .bucket(bucket)
                            .objects(objects)
                            .build());
            
            for (Result<DeleteError> result : results) {
                try {
                    DeleteError error = result.get();
                    log.error("Xóa file MinIO thất bại ({}): {}", error.objectName(), error.message());
                    failedIds.add(idByKey.get(error.objectName()));
                } catch (Exception ex) {
                    log.error("Duyệt kết quả xóa MinIO thất bại: {}", ex.getMessage());
                    return attachments.stream()
                            .map(Attachment::getId)
                            .toList();
                }
            }
        } catch (Exception ex) {
            log.error("Xóa batch MinIO thất bại: {}", ex.getMessage());
            throw new AppException("FILE_DELETE_FAILED",
                    "Xóa file thất bại, vui lòng thử lại", HttpStatus.INTERNAL_SERVER_ERROR);
        }

        List<Attachment> succeeded = attachments.stream()
                .filter(attachment -> !failedIds.contains(attachment.getId()))
                .toList();
        attachmentRepository.deleteAll(succeeded);
        return failedIds;
    }

    private void validate(MultipartFile file, boolean imagesOnly) {
        if (file == null || file.isEmpty()) {
            throw new AppException("FILE_EMPTY",
                    imagesOnly ? "File ảnh rỗng" : "File đính kèm rỗng", HttpStatus.BAD_REQUEST);
        }
        if (file.getSize() > MAX_FILE_SIZE) {
            throw new AppException("FILE_TOO_LARGE",
                    "Kích thước tệp không được vượt quá 5MB", HttpStatus.BAD_REQUEST);
        }
        String contentType = file.getContentType();
        boolean allowed = contentType != null && (
                contentType.equals("image/jpeg")
                        || contentType.equals("image/png")
                        || (!imagesOnly && contentType.equals("application/pdf")));
        if (!allowed) {
            throw new AppException("FILE_TYPE_INVALID",
                    imagesOnly ? "Chỉ chấp nhận ảnh JPG, PNG" : "Chỉ chấp nhận tệp PDF, JPG, PNG",
                    HttpStatus.BAD_REQUEST);
        }
    }

    private Attachment putObject(MultipartFile file, String entityType, Long entityId, Long uploaderId) {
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
        attachment.setFileSize(file.getSize());
        attachment.setUploadedBy(userRepository.getReferenceById(uploaderId));
        return attachment;
    }

    // fileKey ảnh/file chính của nhiều đối tượng 1 lần (tránh N+1 ở màn list)
    @Transactional(readOnly = true)
    public Map<Long, String> primaryFileKeys(String entityType, List<Long> entityIds) {
        if (entityIds == null || entityIds.isEmpty()) {
            return Map.of();
        }
        return attachmentRepository.findByEntityTypeAndEntityIdIn(entityType, entityIds).stream()
                .filter(attachment -> Boolean.TRUE.equals(attachment.getIsPrimary()))
                .collect(Collectors.toMap(
                        Attachment::getEntityId,
                        Attachment::getFileKey,
                        (first, second) -> first));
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

    private String getExtension(String filename) {
        if (filename == null || !filename.contains(".")) {
            return "";
        }
        return filename.substring(filename.lastIndexOf('.') + 1);
    }
}
