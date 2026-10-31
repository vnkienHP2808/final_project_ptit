import { useEffect, useRef } from "react";
import { Icon } from "../../components/Icon";
import type { Workspace } from "./useWorkspace";
import replays from "../../mocks/replays.json";

export function Sidebar({ w }: { w: Workspace }) {
  const mobile = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (w.mobileSidebar) mobile.current?.showModal();
    else mobile.current?.close();
  }, [w.mobileSidebar]);
  const content = (
    <>
      <a className="brand" href="/">
        <span className="brand-mark">
          <Icon name="source" size={24} />
        </span>
        <span>
          SmallBiz <b>AI</b>
          <small>Trợ lý thuế & kế toán</small>
        </span>
      </a>
      <button className="new-chat" disabled={w.busy} onClick={w.startFresh}>
        <Icon name="plus" size={20} />
        Cuộc trò chuyện mới
      </button>
      <div className="sidebar-heading">
        <span>
          {w.mode === "replay" ? "Kết quả đã lưu" : "Cuộc trò chuyện"}
        </span>
        <span>
          {w.mode === "replay"
            ? replays.cases.length
            : w.sessions.filter((s) => s.mode === w.mode).length}
        </span>
      </div>
      {w.mode !== "replay" && (
        <div className="search-wrap">
          <Icon name="search" size={17} />
          <input
            aria-label="Tìm phiên"
            name="session_search"
            autoComplete="off"
            placeholder="Tìm cuộc trò chuyện…"
            value={w.query}
            onChange={(e) => w.setQuery(e.target.value)}
          />
        </div>
      )}
      <nav className="session-list" aria-label="Phiên hội thoại">
        {w.mode === "replay"
          ? replays.cases.map((item) => (
              <button
                disabled={w.busy}
                key={item.id}
                onClick={() => w.loadReplay(item.id)}
                className={`session ${w.active?.replayKey === item.id ? "selected" : ""}`}
                aria-current={
                  w.active?.replayKey === item.id ? "page" : undefined
                }
              >
                <Icon name="source" size={18} />
                <span>
                  <strong>{item.id}</strong>
                  <small>{item.question}</small>
                </span>
                <Icon name="chevron" size={14} />
              </button>
            ))
          : w.sessions
              .filter(
                (s) =>
                  s.mode === w.mode &&
                  s.title.toLowerCase().includes(w.query.toLowerCase()),
              )
              .map((s) => (
                <button
                  disabled={w.busy}
                  key={s.id}
                  className={`session ${w.activeId === s.id ? "selected" : ""}`}
                  onClick={() => void w.openSession(s)}
                  aria-current={w.activeId === s.id ? "page" : undefined}
                >
                  <Icon name="chat" size={17} />
                  <span>{s.title}</span>
                </button>
              ))}
        {w.mode !== "replay" && !w.sessions.some((s) => s.mode === w.mode) && (
          <div className="sidebar-empty">
            <Icon name="chat" size={25} />
            <p>Chưa có cuộc trò chuyện</p>
            <span>
              Bắt đầu một câu hỏi.
              <br />
              Phiên thử sẽ được lưu ở đây.
            </span>
          </div>
        )}
        {w.mode !== "replay" &&
          w.query &&
          !w.sessions.some(
            (s) =>
              s.mode === w.mode &&
              s.title.toLowerCase().includes(w.query.toLowerCase()),
          ) && <p className="search-empty">Không tìm thấy phiên phù hợp.</p>}
      </nav>
      <div className="sidebar-bottom">
        <div className="workspace-note">
          <Icon name="shield" size={21} />
          <div>
            <strong>Không gian thử AI</strong>
            <p>
              {w.publicMode
                ? "Không cần đăng nhập."
                : "Mô phỏng và xem lại kết quả."}
              <br />
              {w.publicMode
                ? "Phiên thử theo trình duyệt."
                : `Model thật đang ${w.liveEnabled ? "sẵn sàng khi chọn" : "khóa"}.`}
            </p>
          </div>
        </div>
        <div className="user">
          <span className="avatar">TN</span>
          <div>
            Người thử nghiệm<small>SmallBiz Manager</small>
          </div>
          <span
            className="local-indicator"
            title={w.publicMode ? "Bản thử trực tuyến" : "Môi trường cục bộ"}
          />
        </div>
      </div>
    </>
  );
  return (
    <>
      <aside
        className="sidebar desktop-sidebar"
        aria-label="Danh sách hội thoại"
      >
        {content}
      </aside>
      <dialog
        ref={mobile}
        className="mobile-sidebar-dialog"
        aria-label="Danh sách phiên"
        onCancel={() => w.setMobileSidebar(false)}
      >
        <button
          className="mobile-close icon-button"
          aria-label="Đóng danh sách phiên"
          onClick={() => w.setMobileSidebar(false)}
        >
          <Icon name="close" />
        </button>
        <aside className="sidebar">{content}</aside>
      </dialog>
    </>
  );
}
