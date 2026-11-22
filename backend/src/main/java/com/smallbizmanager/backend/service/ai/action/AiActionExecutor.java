package com.smallbizmanager.backend.service.ai.action;

import tools.jackson.databind.JsonNode;

// Một loại thao tác agent đề xuất. change() đổi dữ liệu từ "from" sang "to" trong một transaction có khóa dòng:
// hiện tại = to -> DONE không ghi (lần trước đã ghi), = from -> ghi -> DONE, khác -> STALE.
public interface AiActionExecutor {

    String kind();

    ActionOutcome change(JsonNode target, JsonNode from, JsonNode to);
}
