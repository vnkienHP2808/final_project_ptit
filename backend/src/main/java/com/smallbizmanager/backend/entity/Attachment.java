package com.smallbizmanager.backend.entity;

import java.time.Instant;

import org.hibernate.annotations.CreationTimestamp;

import com.smallbizmanager.backend.enums.FileType;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.experimental.FieldDefaults;

@Entity
@Table(name = "attachments")
@Getter
@Setter
@AllArgsConstructor
@NoArgsConstructor
@FieldDefaults(level = AccessLevel.PRIVATE)
public class Attachment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;

    @Column(name = "entity_type", length = 30, nullable = false)
    @NotBlank(message = "Loại đối tượng không được để trống")
    String entityType;

    @Column(name = "entity_id", nullable = false)
    @NotNull(message = "Id đối tượng không được để trống")
    Long entityId;

    @Column(name = "file_key", length = 500, nullable = false, unique = true)
    @NotBlank(message = "Đường dẫn file không được để trống")
    String fileKey;

    @Column(name = "file_name", length = 255, nullable = false)
    @NotBlank(message = "Tên file không được để trống")
    String fileName;

    @Enumerated(EnumType.STRING)
    @Column(name = "file_type", length = 30, nullable = false)
    @NotNull(message = "Loại file không được để trống")
    FileType fileType;

    @Column(name = "file_size", nullable = false)
    @NotNull
    @DecimalMin(value = "0", inclusive = false, message = "Dung lượng file phải lớn hơn 0")
    Long fileSize;

    @Column(name = "is_primary", nullable = false)
    @NotNull
    Boolean isPrimary = false;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "uploaded_by", nullable = false)
    User uploadedBy;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false)
    Instant createdAt;
}
