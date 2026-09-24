package com.smallbizmanager.backend.repository;

import org.springframework.data.jpa.repository.JpaRepository;

import com.smallbizmanager.backend.entity.UserRole;

public interface UserRoleRepository extends JpaRepository<UserRole, Long> {

    void deleteAllByUser_Id(Long userId);
}
