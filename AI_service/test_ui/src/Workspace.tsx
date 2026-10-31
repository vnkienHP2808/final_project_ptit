import { Icon } from "./components/Icon";
import { Modal } from "./components/Modal";
import { Message as MessageView } from "./features/chat/Message";
import { SourceDrawer } from "./features/chat/SourceDrawer";
import { ContextDialog } from "./features/chat/ContextDialog";
import { Sidebar } from "./features/chat/Sidebar";
import { useWorkspace } from "./features/chat/useWorkspace";
import { scenarios } from "./mocks/scenarios";
import replays from "./mocks/replays.json";
import type { Mode } from "./api/client";
import { useState } from "react";

const labels = { mock: "Mô phỏng", replay: "Kết quả cũ", live: "API thật" };
function formatDate(day: string) {
  const date = new Date(`${day}T00:00:00`);
  return Number.isNaN(date.getTime())
    ? "Ngày hiện tại"
    : new Intl.DateTimeFormat("vi-VN").format(date);
}

export function Workspace() {
  const w = useWorkspace();
  const [showProductPicker, setShowProductPicker] = useState(false);
  return (
    <div className={`workspace ${w.source ? "has-source" : ""}`}>
      <a className="skip-link" href="#conversation">
        Đến nội dung hội thoại
      </a>
      <Sidebar w={w} />
      <main>
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            aria-label="Danh sách phiên"
            onClick={() => w.setMobileSidebar(true)}
          >
            <Icon name="menu" />
          </button>
          <div className="page-title">
            <h1>Hỏi đáp thuế</h1>
            <span className="test-badge">Bản thử</span>
          </div>
          <div className="top-actions">
            <span className={`connection ${w.connection}`}>
              <i />
              {w.connection === "ok"
                ? "Gateway sẵn sàng"
                : w.connection === "checking"
                  ? "Đang kết nối…"
                  : "Chưa kết nối"}
            </span>
            <button
              className="icon-button connection-refresh"
              aria-label="Kiểm tra kết nối"
              title="Kiểm tra kết nối"
              onClick={() => void w.checkConnection()}
            >
              <Icon name="refresh" size={17} />
            </button>
            <span className="header-divider" />
            <button
              className="button context-button"
              aria-label="Ngữ cảnh"
              title="Ngữ cảnh tra cứu"
              disabled={w.busy || w.mode === "replay"}
              onClick={() => w.setModal("profile")}
            >
              <Icon name="settings" size={18} />
              <span>Ngữ cảnh</span>
            </button>
            <button
              className="icon-button"
              aria-label="Chẩn đoán"
              title="Chẩn đoán phiên thử"
              onClick={() => w.setModal("debug")}
            >
              <Icon name="code" size={19} />
            </button>
          </div>
        </header>
        <div className="toolbar">
          <div className="mode-tabs" role="group" aria-label="Nguồn phản hồi">
            {(
              (w.publicMode ? ["live"] : ["mock", "replay", "live"]) as Mode[]
            ).map((value) => (
              <button
                key={value}
                aria-pressed={w.mode === value}
                className={w.mode === value ? "active" : ""}
                disabled={w.busy || (value === "live" && !w.liveEnabled)}
                onClick={() => w.changeMode(value)}
                title={
                  value === "live" && !w.liveEnabled
                    ? "Model thật được khóa tại server để giữ credit."
                    : labels[value]
                }
              >
                {value === "mock" && <Icon name="flask" size={15} />}{" "}
                {labels[value]}
                {value === "live" && !w.liveEnabled && (
                  <Icon name="lock" size={13} />
                )}
              </button>
            ))}
          </div>
          {w.mode === "mock" ? (
            <div className="scenario-picker">
              <label htmlFor="scenario">Kịch bản</label>
              <select
                id="scenario"
                aria-label="Kịch bản"
                name="scenario"
                autoComplete="off"
                value={w.scenario}
                disabled={w.busy}
                onChange={(e) => {
                  w.setScenario(e.target.value);
                  w.startFresh();
                }}
              >
                {scenarios.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.title}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <span className={`mode-info ${w.mode === "live" ? "paid" : ""}`}>
              <Icon name={w.mode === "live" ? "shield" : "source"} size={15} />
              {w.mode === "live"
                ? "Gọi model thật, có phí"
                : "Chỉ xem dữ liệu đã lưu"}
            </span>
          )}
        </div>
        <section className="chat-shell" aria-label="Không gian hội thoại">
          {w.replay && (
            <div className="replay-note">
              <Icon name="clock" size={18} />
              <div>
                <strong>{w.replay.id} — Kết quả lịch sử</strong>
                <span>{w.replay.note}</span>
              </div>
            </div>
          )}
          <div
            id="conversation"
            tabIndex={-1}
            className="conversation"
            aria-label="Hội thoại"
            role="log"
            aria-live="polite"
            aria-relevant="additions"
          >
            {!w.messages.length && !w.busy && (
              <div className="welcome">
                <h2>
                  {w.mode === "replay" ? (
                    <>
                      Mở lại một câu trả lời.
                      <br />
                      Kiểm tra từng nguồn.
                    </>
                  ) : (
                    <>
                      Hỏi rõ vấn đề.
                      <br />
                      Hiểu rõ căn cứ.
                    </>
                  )}
                </h2>
                <p>
                  {w.mode === "mock"
                    ? "Chọn một tình huống để thử cách trợ lý trả lời, hỏi thêm dữ kiện và trình bày nguồn trích dẫn."
                    : w.mode === "replay"
                      ? "Những ca dưới đây giữ nguyên câu trả lời và trích dẫn của lượt chạy trước."
                      : "Đặt câu hỏi về thuế và kế toán với ngữ cảnh của anh/chị."}
                </p>
                {w.mode === "mock" && (
                  <div className="starter-list">
                    {scenarios.slice(0, 4).map((s) => (
                      <button
                        key={s.id}
                        onClick={() => void w.send(s.question, s.id)}
                      >
                        <span className={`starter-icon ${s.id}`}>
                          <Icon name={s.icon} size={21} />
                        </span>
                        <span>
                          <strong>{s.title}</strong>
                          <small>{s.hint}</small>
                        </span>
                        <Icon name="chevron" size={17} />
                      </button>
                    ))}
                  </div>
                )}
                {w.mode === "replay" && (
                  <div className="replay-list">
                    {replays.cases.map((r) => (
                      <button key={r.id} onClick={() => w.loadReplay(r.id)}>
                        <span className="replay-id">{r.id}</span>
                        <span>{r.question}</span>
                        <Icon name="chevron" size={16} />
                      </button>
                    ))}
                  </div>
                )}
                {w.mode === "mock" && (
                  <div className="welcome-foot">
                    <Icon name="flask" size={16} />
                    <span>
                      Phản hồi mẫu để thử luồng. Không gọi model và không mất
                      phí.
                    </span>
                  </div>
                )}
              </div>
            )}
            {w.messages.map((message) => (
              <MessageView
                key={message.message_id}
                message={message}
                mode={w.mode}
                busy={w.busy || w.feedbackBusy}
                onSource={w.setSource}
                onProduct={
                  message.message_id === w.messages.at(-1)?.message_id &&
                  w.mode === "live"
                    ? w.chooseProduct
                    : undefined
                }
                onFeedback={(id, correct) => {
                  if (correct) void w.saveFeedback({ id, correct });
                  else {
                    w.setFeedbackTarget({ id, correct });
                    w.setFeedbackNote("");
                  }
                }}
              />
            ))}
            {w.busy && (
              <div role="status" className="waiting">
                <div className="message-avatar">
                  <Icon name="source" size={18} />
                </div>
                <div className="waiting-bubble">
                  <span className="typing">
                    <i />
                    <i />
                    <i />
                  </span>
                  <span>
                    Đang xử lý…
                    {w.waitingSeconds > 0 ? ` ${w.waitingSeconds}s` : ""}
                  </span>
                </div>
              </div>
            )}
            {w.error && (
              <div role="alert" className="error-note">
                <Icon name="alert" size={21} />
                <div>
                  <strong>Chưa hoàn tất thao tác</strong>
                  <p>{w.error}</p>
                  <div className="error-actions">
                    {w.lastRequest && (
                      <button
                        className="button"
                        onClick={() => {
                          w.setDraft(w.lastRequest!.question);
                          w.setError("");
                          setTimeout(() => w.input.current?.focus(), 0);
                        }}
                      >
                        Sửa câu hỏi
                      </button>
                    )}
                    {w.active && w.mode !== "replay" && (
                      <button
                        className="button"
                        onClick={() => void w.reloadHistory()}
                      >
                        Tải lịch sử
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}
            {w.notice && (
              <div role="status" className="notice">
                <Icon name="check" size={17} />
                {w.notice}
              </div>
            )}
            <div ref={w.bottom} />
          </div>
          <div className="composer-area">
            {w.mode === "live" && !showProductPicker && !w.productId && (
              <button
                className="text-button product-attach"
                onClick={() => setShowProductPicker(true)}
              >
                Gắn sản phẩm (tùy chọn)
              </button>
            )}
            {w.mode === "live" && (showProductPicker || w.productId) && (
              <div className="product-picker">
                <label htmlFor="erp-product">Sản phẩm đang hỏi</label>
                <select
                  id="erp-product"
                  value={w.productId || ""}
                  disabled={
                    w.busy || w.productsLoading || Boolean(w.productError)
                  }
                  onChange={(e) =>
                    w.setProductId(
                      e.target.value ? Number(e.target.value) : null,
                    )
                  }
                >
                  <option value="">
                    {w.productsLoading
                      ? "Đang tải sản phẩm…"
                      : "Không chọn · Hỏi chung"}
                  </option>
                  {w.products.map((product) => (
                    <option key={product.id} value={product.id}>
                      {product.name}
                      {product.variants[0]?.sku
                        ? ` · ${product.variants[0].sku}`
                        : ""}
                    </option>
                  ))}
                </select>
                {w.productId && (
                  <button
                    className="text-button"
                    disabled={w.busy}
                    onClick={() => w.setProductId(null)}
                  >
                    Bỏ chọn
                  </button>
                )}
                <button
                  className="text-button"
                  disabled={w.busy}
                  onClick={() => {
                    w.setProductId(null);
                    setShowProductPicker(false);
                  }}
                >
                  Đóng
                </button>
                {w.productError && (
                  <span role="status">
                    {w.productError}{" "}
                    <button className="text-button" onClick={w.reloadProducts}>
                      Tải lại
                    </button>
                  </span>
                )}
              </div>
            )}
            <div className="conversation-tools">
              <div className="context-summary">
                <Icon name="building" size={15} />
                <span>{w.company.business_type || "Chưa có hồ sơ"}</span>
                <span className="context-separator" />
                <Icon name="calendar" size={14} />
                <span>{formatDate(w.date)}</span>
              </div>
              <button
                className="text-button"
                disabled={w.busy || !w.active || w.mode === "replay"}
                onClick={() => void w.reloadHistory()}
              >
                <Icon name="refresh" size={15} />
                Lịch sử
              </button>
            </div>
            <form
              className={`composer ${w.mode === "replay" ? "read-only" : ""}`}
              onSubmit={(e) => {
                e.preventDefault();
                void w.send();
              }}
            >
              <textarea
                ref={w.input}
                name="question"
                autoComplete="off"
                aria-label="Câu hỏi"
                placeholder={
                  w.mode === "replay"
                    ? "Đang xem lại kết quả. Chọn Mô phỏng để bắt đầu cuộc trò chuyện…"
                    : "Hỏi về thuế, kế toán; có thể nhập tên hoặc SKU sản phẩm…"
                }
                value={w.draft}
                disabled={w.busy || w.mode === "replay"}
                maxLength={8000}
                rows={2}
                onChange={(e) => w.setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    void w.send();
                  }
                }}
              />
              <div className="composer-bottom">
                <span className={w.mode === "live" ? "billing-live" : ""}>
                  <Icon
                    name={
                      w.mode === "mock"
                        ? "flask"
                        : w.mode === "replay"
                          ? "source"
                          : "shield"
                    }
                    size={15}
                  />
                  {w.mode === "mock"
                    ? "Mô phỏng, không tính phí"
                    : w.mode === "replay"
                      ? "Kết quả lịch sử"
                      : "Model thật, có phí API"}
                </span>
                <div>
                  <small>
                    {w.draft.length > 7500
                      ? `${w.draft.length}/8000`
                      : "Shift + Enter để xuống dòng"}
                  </small>
                  <button
                    type="submit"
                    className="send"
                    disabled={!w.draft.trim() || w.busy || w.mode === "replay"}
                    aria-label="Gửi câu hỏi"
                  >
                    <Icon name="arrow" size={21} />
                  </button>
                </div>
              </div>
            </form>
            <p className="composer-foot">
              {w.mode === "live"
                ? "Kiểm tra nguồn trích dẫn trước khi áp dụng kết luận."
                : w.mode === "mock"
                  ? "Dữ liệu mô phỏng không phải tư vấn thuế."
                  : "Output cũ được giữ nguyên để tham khảo và kiểm tra."}
            </p>
          </div>
        </section>
      </main>
      {w.source && (
        <SourceDrawer
          source={w.source}
          mode={w.mode}
          onClose={() => w.setSource(null)}
        />
      )}
      {w.modal === "profile" && (
        <ContextDialog
          company={w.company}
          date={w.date}
          onApply={(company, date) => {
            w.setCompany(company);
            w.setDate(date);
          }}
          onClose={() => w.setModal(null)}
        />
      )}
      {w.modal === "debug" && (
        <Modal title="Chẩn đoán phiên thử" onClose={() => w.setModal(null)}>
          <div className="debug-meta">
            <span>
              Nguồn: <strong>{labels[w.mode]}</strong>
            </span>
            <span>Phiên: {w.activeId || "Chưa có"}</span>
          </div>
          {w.mode === "replay" && (
            <p className="muted">
              Source: {replays.source}
              <br />
              SHA256: <code>{replays.source_sha256}</code>
            </p>
          )}
          <details open>
            <summary>Request gần nhất</summary>
            <pre>
              {JSON.stringify(w.lastRequest, null, 2) || "Chưa gửi request"}
            </pre>
          </details>
          <details open>
            <summary>Response gần nhất</summary>
            <pre>
              {JSON.stringify(w.lastResponse, null, 2) || "Chưa nhận response"}
            </pre>
          </details>
          <p className="muted">
            Thời gian đợi đo từ trình duyệt. API chưa cung cấp phí/token hoặc
            thời gian từng node.
          </p>
        </Modal>
      )}
      {w.feedbackTarget && (
        <Modal
          title="Gửi phản hồi"
          onClose={() => {
            if (!w.feedbackBusy) w.setFeedbackTarget(null);
          }}
        >
          <p>
            Đánh dấu câu trả lời cần xem lại. Anh/chị có thể ghi rõ phần cần
            kiểm tra.
          </p>
          <label className="feedback-label">
            Ghi chú (không bắt buộc)
            <textarea
              name="feedback_note"
              autoComplete="off"
              value={w.feedbackNote}
              maxLength={4000}
              rows={4}
              onChange={(e) => w.setFeedbackNote(e.target.value)}
              placeholder="Ví dụ: cần kiểm tra điều kiện áp dụng…"
            />
          </label>
          <div className="modal-actions">
            <button
              className="button"
              disabled={w.feedbackBusy}
              onClick={() => w.setFeedbackTarget(null)}
            >
              Hủy
            </button>
            <button
              className="button primary"
              disabled={w.feedbackBusy}
              onClick={() => void w.saveFeedback()}
            >
              {w.feedbackBusy ? "Đang lưu…" : "Lưu phản hồi"}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}
