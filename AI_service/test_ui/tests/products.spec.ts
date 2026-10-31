import { expect, test } from "@playwright/test";

test("natural product questions show resolved context and ask to choose only when ambiguous", async ({
  page,
}) => {
  const requests: Record<string, unknown>[] = [];
  const tea = { id: 2, name: "Trà xanh", skus: ["TEST-TEA-001"] };
  const tea2 = { id: 3, name: "Trà xanh C2", skus: ["C2-500"] };
  await page.route("**/dev-api/config", (route) =>
    route.fulfill({
      json: {
        live_enabled: true,
        mock_storage: "test",
        public_mode: false,
      },
    }),
  );
  await page.route("**/dev-api/live/ai/chat/products", (route) =>
    route.fulfill({ json: { items: [] } }),
  );
  await page.route("**/dev-api/live/ai/chat", (route) => {
    const body = route.request().postDataJSON();
    requests.push(body);
    const ambiguous = requests.length === 1;
    return route.fulfill({
      json: {
        session_id: body.session_id,
        message_id: `natural-${requests.length}`,
        citations: [],
        confidence: 0,
        answer: ambiguous
          ? "Em tìm thấy hai sản phẩm; anh chọn đúng sản phẩm giúp em."
          : "Cần xác định dạng hàng.",
        clarification: ambiguous
          ? "Hàng hóa hoặc dịch vụ cụ thể cần tra cứu là gì?"
          : null,
        needs_expert: false,
        caveats: [],
        status: ambiguous ? "needs_clarification" : "answered",
        intent: "tax_question",
        trace_id: "synthetic-natural-test",
        product_resolution: ambiguous
          ? {
              status: "ambiguous",
              matched_by: "partial",
              products: [],
              candidates: [tea, tea2],
            }
          : {
              status: "matched",
              matched_by: "selection",
              products: [tea],
              candidates: [],
            },
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: /API thật/ }).click();
  await expect(page.getByLabel("Sản phẩm đang hỏi")).toHaveCount(0);
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Trà xanh bên anh thuế GTGT bao nhiêu?");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(
    page.getByRole("button", { name: "Trà xanh · TEST-TEA-001", exact: true }),
  ).toBeVisible();
  expect(requests[0]).not.toHaveProperty("product_ids");
  await page
    .getByRole("button", { name: "Trà xanh · TEST-TEA-001", exact: true })
    .click();
  await expect(page.getByLabel("Sản phẩm đã nhận diện")).toContainText(
    "TEST-TEA-001",
  );
  await expect(page.getByLabel("Sản phẩm đã nhận diện")).toBeInViewport();
  expect(requests[1].product_ids).toEqual([2]);
  expect(requests[1].question).toBe(requests[0].question);
  await page.screenshot({
    path: "test-results/screenshots/product-natural-desktop.png",
    fullPage: true,
    animations: "disabled",
  });
});

test("ERP product selection is explicit per request and can be cleared", async ({
  page,
}) => {
  const requests: Record<string, unknown>[] = [];
  await page.route("**/dev-api/config", (route) =>
    route.fulfill({
      json: {
        live_enabled: true,
        mock_storage: "test",
        public_mode: false,
      },
    }),
  );
  await page.route("**/dev-api/live/ai/chat/products", (route) =>
    route.fulfill({
      json: {
        items: [
          {
            id: 2,
            name: "Trà xanh",
            variants: [{ id: 2, sku: "TEST-TEA-001", variant_name: "Hộp" }],
          },
        ],
      },
    }),
  );
  await page.route("**/dev-api/live/ai/chat", (route) => {
    const body = route.request().postDataJSON();
    requests.push(body);
    return route.fulfill({
      json: {
        session_id: body.session_id,
        message_id: `product-test-${requests.length}`,
        answer: "Đã nhận sản phẩm cho câu hỏi kiểm thử. Không gọi model.",
        citations: [],
        confidence: 0,
        needs_expert: false,
        caveats: [],
        status: "answered",
        intent: "tax_question",
        trace_id: "synthetic-product-test",
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: /API thật/ }).click();
  await page.getByRole("button", { name: "Gắn sản phẩm (tùy chọn)" }).click();
  await expect(page.getByLabel("Sản phẩm đang hỏi")).toBeEnabled();
  await page.getByLabel("Sản phẩm đang hỏi").selectOption("2");
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Thuế suất mặt hàng này?");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect(
    page.getByText("Đã nhận sản phẩm cho câu hỏi kiểm thử. Không gọi model."),
  ).toBeVisible();
  expect(requests[0].product_ids).toEqual([2]);
  await page.screenshot({
    path: "test-results/screenshots/product-picker-desktop.png",
    fullPage: true,
    animations: "disabled",
  });
  await page.getByRole("button", { name: "Bỏ chọn", exact: true }).click();
  await page
    .getByRole("textbox", { name: "Câu hỏi", exact: true })
    .fill("Hỏi câu khác không chọn sản phẩm.");
  await page.getByRole("button", { name: "Gửi câu hỏi" }).click();
  await expect.poll(() => requests.length).toBe(2);
  expect(requests[1]).not.toHaveProperty("product_ids");
});
