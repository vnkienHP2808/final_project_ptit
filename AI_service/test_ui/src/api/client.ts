export type Mode = "mock" | "replay" | "live";
export type Status =
  | "answered"
  | "needs_clarification"
  | "insufficient_evidence"
  | "out_of_scope"
  | "error";
export interface Citation {
  chunk_id: string;
  document_number?: string | null;
  structure_path?: string | null;
  quote: string;
  label?: string | null;
}
export interface Company {
  business_type?: string;
  tax_method?: string;
  industry?: string;
}
export interface ChatRequest {
  session_id: string;
  question: string;
  company_context: Company;
  as_of_date?: string;
  product_ids?: number[];
}
export interface Product {
  id: number;
  name: string;
  category?: string | null;
  variants: { id: number; sku: string; variant_name: string }[];
}
export interface ChatResponse {
  session_id: string;
  message_id: string;
  answer: string;
  citations: Citation[];
  confidence: number;
  needs_expert: boolean;
  clarification?: string | null;
  caveats: string[];
  status: Status;
  error_code?: string | null;
  citation_check?: Record<string, unknown> | null;
  intent: string;
  trace_id: string;
  product_resolution?: ProductResolution | null;
}
export interface ProductResolution {
  status: "matched" | "ambiguous";
  matched_by: string;
  products: { id: number; name: string; skus: string[] }[];
  candidates: { id: number; name: string; skus: string[] }[];
  more_candidates?: boolean;
}
export interface Message {
  message_id: string;
  role: "user" | "assistant" | "expert";
  content: string;
  citations: Citation[];
  clarification?: string | null;
  caveats?: string[];
  needs_expert?: boolean;
  confidence?: number;
  is_correct?: boolean | null;
  response?: ChatResponse;
  elapsed?: number;
  product_resolution?: ProductResolution | null;
}
export interface History {
  session_id: string;
  title: string;
  status: string;
  messages: Message[];
}
export class ApiError extends Error {
  constructor(
    message: string,
    public status = 0,
  ) {
    super(message);
  }
}

async function json<T>(path: string, body?: unknown): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 110_000);
  try {
    const response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      signal: controller.signal,
      headers:
        body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      redirect: "error",
    });
    let data: unknown;
    try {
      data = await response.json();
    } catch {
      throw new ApiError(
        "Gateway không trả JSON. Kiểm tra gateway cổng 8010.",
        response.status,
      );
    }
    if (!response.ok) {
      const detail = (data as { detail?: unknown }).detail;
      throw new ApiError(
        typeof detail === "string"
          ? detail
          : `Request không thành công (HTTP ${response.status}).`,
        response.status,
      );
    }
    return data as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError")
      throw new ApiError(
        "Đã ngừng chờ. Backend có thể vẫn xử lý; kiểm tra lịch sử trước khi gửi lại.",
      );
    throw new ApiError(
      "Không kết nối được gateway. Kiểm tra dịch vụ cục bộ tại cổng 8010.",
    );
  } finally {
    window.clearTimeout(timeout);
  }
}
const base = (mode: Exclude<Mode, "replay">) => `/dev-api/${mode}/ai/chat`;
export const getProducts = () =>
  json<{ items: Product[] }>(`${base("live")}/products`);
export const getConfig = () =>
  json<{ live_enabled: boolean; mock_storage: string; public_mode?: boolean }>(
    "/dev-api/config",
  );
export async function ask(
  mode: Exclude<Mode, "replay">,
  request: ChatRequest,
  scenario: string,
): Promise<ChatResponse> {
  const data = await json<ChatResponse>(
    `${base(mode)}${mode === "mock" ? `?scenario=${encodeURIComponent(scenario)}` : ""}`,
    request,
  );
  const statuses = [
    "answered",
    "needs_clarification",
    "insufficient_evidence",
    "out_of_scope",
    "error",
  ];
  if (
    !statuses.includes(data.status) ||
    typeof data.message_id !== "string" ||
    typeof data.answer !== "string" ||
    !Array.isArray(data.citations) ||
    !Array.isArray(data.caveats) ||
    data.session_id !== request.session_id
  ) {
    throw new ApiError(
      "Response không khớp hợp đồng chat. Xem lại backend; không tự gửi lại.",
    );
  }
  return data;
}
export const history = (mode: Exclude<Mode, "replay">, id: string) =>
  json<History>(`${base(mode)}/${encodeURIComponent(id)}`);
export const feedback = (
  mode: Exclude<Mode, "replay">,
  session: string,
  message: string,
  is_correct: boolean,
  note: string,
) =>
  json<{ status: string }>(
    `${base(mode)}/${encodeURIComponent(session)}/messages/${encodeURIComponent(message)}/feedback`,
    { is_correct, note: note || null },
  );
