package com.smallbizmanager.backend.service.ai;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;

import org.junit.jupiter.api.Test;

import com.smallbizmanager.backend.enums.Group;

// spec 2026-11-21-agent-confirmed-actions §4.3: claim/result chỉ Java gọi, proxy chung từ chối kể cả OWNER
class AiRoutePolicyTest {

    final AiRoutePolicy policy = new AiRoutePolicy();

    @Test
    void theProxyRefusesClaimAndResultForEveryone() {
        assertThat(policy.isAllowed("POST", "/actions/55555555-5555-5555-5555-555555555555/claim", Set.of("OWNER")))
                .isFalse();
        assertThat(policy.isAllowed("POST", "/actions/55555555-5555-5555-5555-555555555555/result/", Set.of("OWNER")))
                .isFalse();
    }

    @Test
    void readingAndDismissingACardIsChat() {
        assertThat(policy.groupOf("GET", "/actions/55555555-5555-5555-5555-555555555555")).isEqualTo(Group.CHAT);
        assertThat(policy.isAllowed("POST", "/actions/55555555-5555-5555-5555-555555555555/dismiss",
                Set.of("SALES"))).isTrue();
    }

    static final String ID = "55555555-5555-5555-5555-555555555555";

    @Test
    void percentEncodedSpellingsAreRefused() {
        assertThat(policy.isAllowed("POST", "/actions/" + ID + "/cla%69m", Set.of("OWNER"))).isFalse();
        assertThat(policy.isAllowed("POST", "/actions/" + ID + "/%72esult", Set.of("OWNER"))).isFalse();
    }

    @Test
    void onlyReadAndDismissAreAllowedUnderActions() {
        assertThat(policy.isAllowed("get", "/actions/" + ID, Set.of("SALES"))).isTrue();
        assertThat(policy.isAllowed("POST", "/actions/" + ID + "/dismiss", Set.of("SALES"))).isTrue();
        assertThat(policy.isAllowed("POST", "/actions/" + ID, Set.of("SALES"))).isFalse();
        assertThat(policy.isAllowed("GET", "/actions/" + ID + "/dismiss", Set.of("SALES"))).isFalse();
        assertThat(policy.isAllowed("GET", "/actions/not-a-uuid", Set.of("SALES"))).isFalse();
    }

    @Test
    void encodedPrefixesAreDecodedBeforeTheGates() {
        assertThat(policy.isAllowed("POST", "/%61ctions/" + ID + "/claim", Set.of("OWNER"))).isFalse();
        assertThat(policy.isAllowed("POST", "/%61ctions/" + ID + "/result", Set.of("OWNER"))).isFalse();
        assertThat(policy.isAllowed("POST", "/%64ocuments/upload", Set.of("SALES"))).isFalse();
        assertThat(policy.isAllowed("POST", "/%64ocuments/upload", Set.of("TAX_REVIEWER"))).isTrue();
        assertThat(policy.isAllowed("POST", "/%74ax/check", Set.of("SALES"))).isFalse();
        assertThat(policy.isAllowed("POST", "/%74ax/check", Set.of("ACCOUNTANT"))).isTrue();
    }

    @Test
    void malformedEscapeIsRefusedAndAnEncodedLegitimateReadIsAllowed() {
        assertThat(policy.isAllowed("GET", "/actions/%zz", Set.of("SALES"))).isFalse();
        assertThat(policy.isAllowed("GET", "/actions/5555555%35-5555-5555-5555-555555555555", Set.of("SALES")))
                .isTrue();
    }

    // spec AI 2026-11-30-chat-file-attachments §6: đính kèm và gỡ file của cuộc trò chuyện là quyền chat, như câu hỏi
    @Test
    void chatFilesBelongToTheChatGroupLikeAQuestion() {
        assertThat(policy.groupOf("POST", "/chat/s1/files")).isEqualTo(Group.CHAT);
        assertThat(policy.groupOf("DELETE", "/chat/s1/files/0b6c1d2e-0000-4000-8000-000000000001"))
                .isEqualTo(Group.CHAT);
        assertThat(policy.isAllowed("POST", "/chat/s1/files", Set.of("ACCOUNTANT"))).isTrue();
        assertThat(policy.isAllowed("POST", "/chat/s1/files", Set.of("SALES"))).isTrue();
    }

    // spec 2026-11-27-product-import §10: route ghép cột chỉ Java gọi (AiColumnMapper), FE không gọi thẳng qua proxy
    @Test
    void theProxyRefusesProductImportForEveryone() {
        assertThat(policy.isAllowed("POST", "/product-import/map-columns", Set.of("OWNER"))).isFalse();
        assertThat(policy.isAllowed("POST", "/Product-Import/map-columns", Set.of("OWNER"))).isFalse();
        assertThat(policy.isAllowed("POST", "/product%2Dimport/map-columns", Set.of("OWNER"))).isFalse();
    }
}
