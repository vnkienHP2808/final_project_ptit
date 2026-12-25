package com.smallbizmanager.backend.repository;

import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.smallbizmanager.backend.entity.User;

public interface UserRepository extends JpaRepository<User, Long> {

    Optional<User> findByUsername(String username);

    boolean existsByUsername(String username);

    boolean existsByEmail(String email);

    Optional<User> findByEmail(String email);

    @Query("SELECT ur.role.code FROM UserRole ur WHERE ur.user.username = :username")
    List<String> findRoleCodesByUsername(@Param("username") String username);

    @Query("SELECT ur.user.username, ur.role.code FROM UserRole ur WHERE ur.user.username IN :usernames")
    List<Object[]> findRoleCodesByUsernames(@Param("usernames") List<String> usernames);

    @Query(value = """
            SELECT DISTINCT u FROM User u
            LEFT JOIN UserRole ur ON ur.user = u
            LEFT JOIN ur.role r
            WHERE (:keyword IS NULL
                OR LOWER(u.fullName) LIKE :keyword
                OR LOWER(u.username) LIKE :keyword
                OR LOWER(u.email) LIKE :keyword
                OR u.phone LIKE :keyword)
              AND (CAST(u.status AS string) = COALESCE(:status, CAST(u.status AS string)))
              AND (r.code = COALESCE(:role, r.code))
              AND (:includeInactive = TRUE OR :status IS NOT NULL OR CAST(u.status AS string) <> 'INACTIVE')
            """,
            countQuery = """
            SELECT COUNT(DISTINCT u) FROM User u
            LEFT JOIN UserRole ur ON ur.user = u
            LEFT JOIN ur.role r
            WHERE (:keyword IS NULL
                OR LOWER(u.fullName) LIKE :keyword
                OR LOWER(u.username) LIKE :keyword
                OR LOWER(u.email) LIKE :keyword
                OR u.phone LIKE :keyword)
              AND (CAST(u.status AS string) = COALESCE(:status, CAST(u.status AS string)))
              AND (r.code = COALESCE(:role, r.code))
              AND (:includeInactive = TRUE OR :status IS NOT NULL OR CAST(u.status AS string) <> 'INACTIVE')
            """)
    Page<User> searchUsers(
            @Param("keyword") String keyword,
            @Param("status") String status,
            @Param("role") String role,
            @Param("includeInactive") boolean includeInactive,
            Pageable pageable);
}
