import type { Citation, Message as ChatMessage, Mode } from "../../api/client";
import { Icon } from "../../components/Icon";
import { RichAnswer } from "./RichAnswer";

const labels = { mock: "Mô phỏng", replay: "Kết quả cũ", live: "API thật" };
const statuses = {
  answered: "Đã trả lời",
  needs_clarification: "Cần bổ sung",
  insufficient_evidence: "Chưa đủ nguồn",
  out_of_scope: "Ngoài phạm vi",
  error: "Có lỗi",
};

interface Props {
  message: ChatMessage;
  mode: Mode;
  busy: boolean;
  onSource: (c: Citation) => void;
  onFeedback: (id: string, correct: boolean) => void;
  onProduct?: (id: number) => void;
}
export function Message({
  message,
  mode,
  busy,
  onSource,
  onFeedback,
  onProduct,
}: Props) {
  const response = message.response;
  const citations = response?.citations || message.citations || [];
  const needsExpert = message.needs_expert || response?.needs_expert;
  const clarification = message.clarification || response?.clarification;
  const product = response?.product_resolution || message.product_resolution;
  const isClarification =
    response?.status === "needs_clarification" || Boolean(clarification);
  const isGenericNeedInfo =
    message.content.trim() ===
    "Cần thêm thông tin để trả lời chính xác câu hỏi này.";

  const isUser = message.role === "user";

  return (
    <article className={`message ${message.role}`}>
      <div
        className={`message-avatar ${isUser ? "person" : ""}`}
        aria-hidden="true"
      >
        {isUser ? (
          "TN"
        ) : (
          <Icon name={isClarification ? "chat" : "source"} size={18} />
        )}
      </div>
      <div className="message-body">
        <div className="message-meta">
          <strong>
            {isUser
              ? "Anh/chị"
              : message.role === "expert"
                ? "Chuyên gia"
                : "Trợ lý AI"}
          </strong>
          {!isUser && <span>{labels[mode]}</span>}
          {message.elapsed !== undefined && (
            <small>{message.elapsed.toFixed(1)}s · phía UI</small>
          )}
        </div>
        {isUser ? (
          <div className="message-bubble user-bubble">
            <div className="answer-text">{message.content}</div>
          </div>
        ) : (
          <div className="message-bubble assistant-bubble">
            {product?.status === "matched" && (
              <div
                className="resolved-products"
                aria-label="Sản phẩm đã nhận diện"
              >
                Đang đối chiếu:{" "}
                {product.products
                  .map((p) => `${p.name}${p.skus[0] ? ` · ${p.skus[0]}` : ""}`)
                  .join(", ")}
              </div>
            )}
            {product?.status === "ambiguous" && (
              <div className="product-choices" aria-label="Chọn đúng sản phẩm">
                {product.candidates.map((candidate) => (
                  <button
                    type="button"
                    key={candidate.id}
                    disabled={busy || !onProduct}
                    onClick={() => onProduct?.(candidate.id)}
                  >
                    {candidate.name}
                    {candidate.skus[0] ? ` · ${candidate.skus[0]}` : ""}
                  </button>
                ))}
                {product.more_candidates && (
                  <p>
                    Còn kết quả khác; anh/chị có thể nhập SKU hoặc tên đầy đủ.
                  </p>
                )}
              </div>
            )}
            {isClarification && clarification ? (
              <div className="clarification-response">
                <div className="clarification-card">
                  <div className="clarification-card-header">
                    <Icon name="chat" size={16} />
                    <span>Trợ lý cần bổ sung thông tin</span>
                  </div>
                  <div className="clarification-question">{clarification}</div>
                  <p className="clarification-hint">
                    Anh/chị hãy nhập câu trả lời vào ô bên dưới để trợ lý tiếp
                    tục tra cứu chính xác.
                  </p>
                </div>
                {message.content &&
                  !isGenericNeedInfo &&
                  message.content !== clarification && (
                    <RichAnswer
                      text={message.content}
                      citations={citations}
                      onCitation={onSource}
                    />
                  )}
              </div>
            ) : (
              <RichAnswer
                text={message.content}
                citations={citations}
                onCitation={onSource}
              />
            )}
            {(response || isClarification) && (
              <div
                className={`status-label ${
                  response?.status ||
                  (isClarification ? "needs_clarification" : "answered")
                }`}
              >
                <span className="small-dot" />
                {statuses[response?.status || "needs_clarification"]}
                {response?.error_code && <code>{response.error_code}</code>}
              </div>
            )}
            {needsExpert && (
              <div className="expert-note">
                <Icon name="shield" size={16} />
                Cần chuyên gia kiểm tra trước khi sử dụng kết luận.
              </div>
            )}
            {citations.length > 0 && (
              <div className="source-chips">
                {citations.map((c, i) => (
                  <button
                    key={`${c.chunk_id}-${i}`}
                    onClick={() => onSource(c)}
                  >
                    <Icon name="source" size={14} />
                    <span>{c.label || `C${i + 1}`}</span>
                    {c.document_number || "Nguồn trích dẫn"}
                    <Icon name="chevron" size={12} />
                  </button>
                ))}
              </div>
            )}
            {(response?.caveats || message.caveats || []).length > 0 && (
              <details className="caveats">
                <summary>Lưu ý kèm câu trả lời</summary>
                <ul>
                  {(response?.caveats || message.caveats || []).map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </details>
            )}
            {message.role !== "user" && mode !== "replay" && (
              <div className="feedback-actions">
                <span>Phản hồi về câu trả lời</span>
                {[true, false].map((correct) => (
                  <button
                    key={String(correct)}
                    className={message.is_correct === correct ? "chosen" : ""}
                    disabled={busy}
                    onClick={() => onFeedback(message.message_id, correct)}
                  >
                    {correct ? "Đúng / Hữu ích" : "Cần xem lại"}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
