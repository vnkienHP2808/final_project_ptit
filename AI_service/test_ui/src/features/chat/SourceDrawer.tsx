import { useEffect, useRef } from "react";
import type { Citation, Mode } from "../../api/client";
import { Icon } from "../../components/Icon";

export function SourceDrawer({
  source,
  mode,
  onClose,
}: {
  source: Citation;
  mode: Mode;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current!;
    const desktop = window.matchMedia("(min-width: 1200px)");
    function arrange() {
      if (element.open) element.close();
      if (desktop.matches) element.show();
      else element.showModal();
    }
    function escape(event: KeyboardEvent) {
      if (
        event.key === "Escape" &&
        desktop.matches &&
        !document.querySelector("dialog:modal")
      )
        onClose();
    }
    arrange();
    desktop.addEventListener("change", arrange);
    window.addEventListener("keydown", escape);
    return () => {
      desktop.removeEventListener("change", arrange);
      window.removeEventListener("keydown", escape);
      element.close();
    };
  }, []);
  return (
    <dialog
      ref={dialog}
      className="source-modal"
      aria-label="Nguồn trích dẫn"
      onCancel={onClose}
    >
      <aside className="source-drawer">
        <header>
          <span className="eyebrow">Nguồn trích dẫn {source.label}</span>
          <button
            className="icon-button"
            aria-label="Đóng nguồn"
            onClick={onClose}
          >
            <Icon name="close" />
          </button>
        </header>
        <span className="source-file">
          <Icon name="source" size={26} />
        </span>
        <h2>{source.document_number || "Nguồn trích dẫn"}</h2>
        <p className="source-path">{source.structure_path}</p>
        <div className="quote-label">
          {source.label || "Trích dẫn"} · Nguyên văn được trả về
        </div>
        <blockquote>{source.quote}</blockquote>
        <div className="source-provenance">
          <Icon name="shield" size={17} />
          <span>
            {mode === "mock"
              ? "Nguồn mô phỏng để kiểm tra hiển thị."
              : mode === "replay"
                ? "Trích dẫn từ output lịch sử; chưa đánh giá lại bản code mới."
                : "Nguồn do AI Service trả về."}
          </span>
        </div>
        <code className="chunk-id">Chunk: {source.chunk_id}</code>
        <button className="button" onClick={onClose}>
          Quay lại hội thoại
        </button>
      </aside>
    </dialog>
  );
}
