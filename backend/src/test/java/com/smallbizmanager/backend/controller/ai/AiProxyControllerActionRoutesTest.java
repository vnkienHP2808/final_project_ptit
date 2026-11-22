package com.smallbizmanager.backend.controller.ai;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.method.annotation.AuthenticationPrincipalArgumentResolver;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import com.smallbizmanager.backend.service.ai.AiProxyService;
import com.smallbizmanager.backend.service.ai.TaxAlertFeedbackService;
import com.smallbizmanager.backend.service.ai.action.AiActionService;

// confirm/undo are explicit routes: they must reach AiActionService and never the generic /** proxy
class AiProxyControllerActionRoutesTest {

    static final UUID ID = UUID.fromString("55555555-5555-5555-5555-555555555555");

    final AiProxyService proxy = mock(AiProxyService.class);
    final AiActionService actions = mock(AiActionService.class);
    final MockMvc mvc = MockMvcBuilders
            .standaloneSetup(new AiProxyController(proxy, mock(TaxAlertFeedbackService.class), actions))
            .setCustomArgumentResolvers(new AuthenticationPrincipalArgumentResolver()).build();

    @Test
    void confirmIsHandledByTheActionService() throws Exception {
        when(actions.confirm(eq(ID), any())).thenReturn(ResponseEntity.ok(new byte[0]));
        mvc.perform(post("/api/ai/actions/" + ID + "/confirm")).andExpect(status().isOk());
        verify(actions).confirm(eq(ID), any());
        verify(proxy, never()).forward(any(), any());
    }

    @Test
    void undoIsHandledByTheActionService() throws Exception {
        when(actions.undo(eq(ID), any())).thenReturn(ResponseEntity.ok(new byte[0]));
        mvc.perform(post("/api/ai/actions/" + ID + "/undo")).andExpect(status().isOk());
        verify(actions).undo(eq(ID), any());
        verify(proxy, never()).forward(any(), any());
    }
}
