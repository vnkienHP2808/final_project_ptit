package com.smallbizmanager.backend.repository;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.Attachment;

public interface AttachmentRepository extends JpaRepository<Attachment, Long> {
    List<Attachment> findByEntityTypeAndEntityIdIn(String entityType, List<Long> entityIds);

    // Lấy toàn bộ file của 1 đối tượng (để hạ is_primary khi thay file mới)
    List<Attachment> findByEntityTypeAndEntityId(String entityType, Long entityId);
}
