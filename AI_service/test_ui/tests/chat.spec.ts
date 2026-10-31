import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.beforeEach(async ({ page }) => {
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    return ["127.0.0.1", "localhost"].includes(url.hostname)
      ? route.continue()
      : route.abort();
  });
  await page.goto("/");
  await expect(page.getByText("Gateway sẵn sàng")).toBeVisible();
  await page.evaluate(async () => {
    await document.fonts.ready;
  });
});

test("home explains the mode and cannot call a live model", async ({
  page,
}) => {
  await expect(
    page.getByRole("heading", { name: /Hỏi rõ vấn đề/ }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: /API thật/ })).toBeDisabled();
  const disabled = await page.request.post("/dev-api/live/ai/chat", {
    data: {
      session_id: "ui-test-11111111-1111-4111-8111-111111111111",
      question: "must stay blocked",
    },
  });
  expect(disabled.status()).toBe(403);
  await page.screenshot({
    path: "test-results/screenshots/home-desktop.png",
    fullPage: true,
  });
});

test("public deployment opens real chat without login or mock tabs", async ({
  page,
}) => {
  let calls = 0;
  await page.route("**/dev-api/config", (route) =>
    route.fulfill({
      json: { live_enabled: true, public_mode: true, mock_storage: "disabled" },
    }),
  );
  await page.route("**/dev-api/live/ai/chat", (route) => {
    calls += 1;
    const req = route.request().postDataJSON();
    return route.fulfill({
      json: {
        session_id: req.session_id,
        message_id: "public-synthetic-answer",
        answer: "Phản hồi kiểm thử public.",
        citations: [],
        confidence: 1,
        needs_expert: false,
        clarification: null,
        caveats: [],
        status: "answered",
        error_code: null,
        citation_check: null,
        intent: "conversation",
        trace_id: "synthetic-public",
      },
    });
  });
  await page.reload();
  await expect(
    page.getByRole("button", { name: "API thật", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.getByRole("button", { name: "Mô phỏng", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("complementary", { name: "Danh sách hội thoại" }).getByText("Không cần đăng nhập."),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Chào cậu");
  await page.getByRole("button", { name: "Gửi câu hỏi", exact: true }).click();
  await expect(
    page.getByText("Phản hồi kiểm thử public.", { exact: true }),
  ).toBeVisible();
  expect(calls).toBe(1);
});

test("context edits are discarded unless applied", async ({ page }) => {
  await page.getByRole("button", { name: "Ngữ cảnh", exact: true }).click();
  await page
    .getByLabel("Loại hình kinh doanh")
    .selectOption({ label: "Hộ kinh doanh" });
  await page.getByRole("button", { name: "Hủy thay đổi" }).click();
  await page.getByRole("button", { name: "Ngữ cảnh", exact: true }).click();
  await expect(page.getByLabel("Loại hình kinh doanh")).toHaveValue("");
  await page.keyboard.press("Escape");
  await page
    .getByRole("button", { name: "Cuộc trò chuyện mới", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Cuộc trò chuyện mới", exact: true })
    .click();
  await expect(
    page
      .getByRole("navigation", { name: "Phiên hội thoại" })
      .getByRole("button"),
  ).toHaveCount(0);
});

test("positive feedback is one click and desktop sources do not block typing", async ({
  page,
}) => {
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await page
    .getByRole("button", { name: "Đúng / Hữu ích", exact: true })
    .click();
  await expect(
    page.getByText("Đã lưu phản hồi cho câu trả lời."),
  ).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("button", { name: /C1 TÀI LIỆU MÔ PHỎNG/ }).click();
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Hỏi tiếp khi đang đọc nguồn");
  await expect(
    page.getByRole("dialog", { name: "Nguồn trích dẫn" }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("home and source views satisfy automated accessibility checks", async ({
  page,
}) => {
  const check = async () => {
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(results.violations).toEqual([]);
  };
  await check();
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await page.getByRole("button", { name: /C1 TÀI LIỆU MÔ PHỎNG/ }).click();
  await check();
  await page.setViewportSize({ width: 390, height: 844 });
  await check();
});

test("assistant markdown keeps source actions and cannot render injected HTML", async ({
  page,
}) => {
  await page.route("**/dev-api/mock/ai/chat*", async (route) => {
    const original = await route.fetch();
    const body = await original.json();
    body.answer =
      '**Kết luận mẫu**\n\n- Nội dung cần kiểm tra [C1]\n\n<img src="x" onerror="window.injected=1">';
    await route.fulfill({ response: original, json: body });
  });
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await expect(
    page
      .locator(".message.assistant strong")
      .filter({ hasText: "Kết luận mẫu" }),
  ).toBeVisible();
  await expect(page.locator(".message.assistant .answer-text li")).toHaveCount(
    1,
  );
  await expect(page.locator(".message.assistant img")).toHaveCount(0);
  expect(
    await page.evaluate(() => Reflect.get(window, "injected")),
  ).toBeUndefined();
  await page.getByRole("button", { name: "Mở nguồn C1", exact: true }).click();
  await expect(
    page.getByRole("dialog", { name: "Nguồn trích dẫn" }),
  ).toBeVisible();
});

test("answer opens the exact quoted source and diagnostic response", async ({
  page,
}) => {
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await expect(page.getByText("Đã trả lời", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: /C1 TÀI LIỆU MÔ PHỎNG/ }).click();
  const source = page.getByRole("dialog", { name: "Nguồn trích dẫn" });
  await expect(source.locator("blockquote")).toHaveText(
    "Đoạn văn mẫu dùng để kiểm tra việc mở và hiển thị trích dẫn trên giao diện.",
  );
  await page.screenshot({
    path: "test-results/screenshots/source-desktop.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Đóng nguồn" }).click();
  await page.getByRole("button", { name: "Chẩn đoán" }).click();
  await expect(
    page.getByRole("dialog").getByText(/mock-/, { exact: false }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("profile is sent with a multi-turn clarification", async ({ page }) => {
  await page.getByRole("button", { name: "Ngữ cảnh" }).click();
  await page
    .getByLabel("Loại hình kinh doanh")
    .selectOption({ label: "Doanh nghiệp" });
  await page.getByLabel("Ngày áp dụng").fill("2026-10-16");
  await page
    .getByRole("button", { name: "Áp dụng cho câu hỏi tiếp theo" })
    .click();
  await page
    .getByRole("button", { name: /Hỏi thêm dữ kiện Thử một cuộc hội thoại/ })
    .click();
  await expect(
    page.getByText("Anh/chị sử dụng xe cho mục đích nào?", { exact: true }),
  ).toBeVisible();
  const request = page.waitForRequest(
    (r) => r.method() === "POST" && r.url().includes("/dev-api/mock/ai/chat"),
  );
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Xe chỉ dùng trong văn phòng.");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  const sent = (await request).postDataJSON();
  expect(sent.company_context.business_type).toBe("Doanh nghiệp");
  expect(sent.as_of_date).toBe("2026-10-16");
  await expect(page.getByText(/Đã nhận dữ kiện bổ sung/)).toBeVisible();
  await expect(page.locator(".message.assistant")).toHaveCount(2);
});

test("feedback and session history survive page reload", async ({ page }) => {
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await page.getByRole("button", { name: "Cần xem lại", exact: true }).click();
  await page
    .getByLabel("Ghi chú (không bắt buộc)")
    .fill("Kiểm tra lại kết luận.");
  await page.getByRole("button", { name: "Lưu phản hồi", exact: true }).click();
  await expect(
    page.getByText("Đã lưu phản hồi cho câu trả lời."),
  ).toBeVisible();
  await page.reload();
  await page
    .getByRole("button", {
      name: "Cho tôi xem một câu trả lời có trích dẫn.",
      exact: true,
    })
    .click();
  await expect(
    page.getByText("Cần chuyên gia kiểm tra trước khi sử dụng kết luận."),
  ).toBeVisible();
  await expect(page.locator(".message")).toHaveCount(2);
  await expect(
    page.getByRole("button", { name: "Cần xem lại", exact: true }),
  ).toHaveClass(/chosen/);
});

test("old output is read only, labelled and cannot generate new answers", async ({
  page,
}) => {
  let requests = 0;
  page.on("request", (r) => {
    if (r.method() === "POST") requests++;
  });
  await page.getByRole("button", { name: "Kết quả cũ", exact: true }).click();
  await page
    .getByRole("navigation", { name: "Phiên hội thoại" })
    .getByRole("button", { name: /^gqa_003/ })
    .click();
  await expect(
    page.getByText(
      "Audit đã phát hiện kết luận thiếu dữ kiện trong output cũ này.",
    ),
  ).toBeVisible();
  await expect(
    page.getByRole("textbox", { name: "Câu hỏi", exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Gửi câu hỏi" }),
  ).toBeDisabled();
  await expect(page.locator(".message.assistant")).toHaveCount(1);
  expect(requests).toBe(0);
});

test("401 remains an error without retries or silent mock fallback", async ({
  page,
}) => {
  let count = 0;
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().includes("/ai/chat")) count++;
  });
  await page.getByLabel("Kịch bản").selectOption("unauthorized");
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("test auth");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(page.getByRole("alert")).toContainText("HTTP 401");
  await expect(page.locator(".message.assistant")).toHaveCount(0);
  expect(count).toBe(1);
});

test("pending request prevents duplicate sends and error_code is shown", async ({
  page,
}) => {
  let count = 0;
  page.on("request", (r) => {
    if (r.method() === "POST" && r.url().includes("/ai/chat")) count++;
  });
  await page.getByLabel("Kịch bản").selectOption("slow");
  const input = page.getByRole("textbox", { name: "Câu hỏi", exact: true });
  await input.fill("Một request đang chờ");
  await input.press("Enter");
  await expect(input).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Gửi câu hỏi" }),
  ).toBeDisabled();
  await expect(page.getByText("Đã trả lời", { exact: true })).toBeVisible();
  expect(count).toBe(1);
  await page.getByLabel("Kịch bản").selectOption("error");
  await input.fill("test deadline");
  await input.press("Enter");
  await expect(
    page.getByText("deadline_exceeded", { exact: true }),
  ).toBeVisible();
});

test("network failure does not fabricate an answer", async ({ page }) => {
  await page.route("**/dev-api/mock/ai/chat*", (route) => route.abort());
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await expect(page.getByRole("alert")).toContainText(
    "Không kết nối được gateway",
  );
  await expect(page.locator(".message.assistant")).toHaveCount(0);
});

test("mobile layout fits and can open a source", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: "test-results/screenshots/home-mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await page.getByRole("button", { name: /C1 TÀI LIỆU MÔ PHỎNG/ }).click();
  await expect(
    page.getByRole("dialog", { name: "Nguồn trích dẫn" }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/screenshots/source-mobile.png",
    fullPage: true,
  });
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("dialog", { name: "Nguồn trích dẫn" }),
  ).toHaveCount(0);
  await page
    .getByRole("button", { name: "Danh sách phiên", exact: true })
    .click();
  await page
    .getByRole("button", {
      name: "Cho tôi xem một câu trả lời có trích dẫn.",
      exact: true,
    })
    .click();
  await expect(page.getByText("Đã trả lời", { exact: true })).toBeVisible();
});

test("compact home stays accessible and narrow layouts keep controls visible", async ({
  page,
}) => {
  for (const width of [320, 768]) {
    await page.setViewportSize({ width, height: 844 });
    await expect(
      page.getByRole("button", { name: "Ngữ cảnh", exact: true }),
    ).toBeVisible();
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(results.violations).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    const picker = await page.getByLabel("Kịch bản").boundingBox();
    expect(picker!.x + picker!.width).toBeLessThanOrEqual(width);
  }
});

test("follow-up keeps the conversation title searchable", async ({ page }) => {
  await page
    .getByRole("button", { name: /Hỏi thêm dữ kiện Thử một cuộc hội thoại/ })
    .click();
  await expect(
    page.getByText("Anh/chị sử dụng xe cho mục đích nào?", { exact: true }),
  ).toBeVisible();
  const firstTitle = await page
    .getByRole("navigation", { name: "Phiên hội thoại" })
    .getByRole("button")
    .innerText();
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Xe chỉ dùng trong văn phòng.");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(page.getByText(/Đã nhận dữ kiện bổ sung/)).toBeVisible();
  await expect(
    page
      .getByRole("navigation", { name: "Phiên hội thoại" })
      .getByRole("button"),
  ).toHaveText(firstTitle);
});

test("long quotes remain readable while the source panel changes layout", async ({
  page,
}) => {
  const quote = "Đoạn trích dài cần đọc đủ điều kiện áp dụng. ".repeat(120);
  await page.route("**/dev-api/mock/ai/chat*", async (route) => {
    const original = await route.fetch();
    const body = await original.json();
    body.citations[0].quote = quote;
    await route.fulfill({ response: original, json: body });
  });
  await page
    .getByRole("button", { name: /Trả lời có nguồn Xem câu trả lời/ })
    .click();
  await page.getByRole("button", { name: /C1 TÀI LIỆU MÔ PHỎNG/ }).click();
  const source = page.getByRole("dialog", { name: "Nguồn trích dẫn" });
  for (const width of [320, 768, 1200]) {
    await page.setViewportSize({ width, height: 844 });
    await expect(source).toBeVisible();
    await expect(source.locator("blockquote")).toHaveText(quote);
    const bounds = await source.boundingBox();
    expect(bounds!.x).toBeGreaterThanOrEqual(0);
    expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width);
    const back = source.getByRole("button", { name: "Quay lại hội thoại" });
    await back.scrollIntoViewIfNeeded();
    await expect(back).toBeInViewport();
  }
  await source.getByRole("button", { name: "Quay lại hội thoại" }).click();
  await expect(source).toHaveCount(0);
  await expect(
    page.getByRole("textbox", { name: "Câu hỏi", exact: true }),
  ).toBeEnabled();
});
