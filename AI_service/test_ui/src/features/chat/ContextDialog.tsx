import { useState } from "react";
import type { Company } from "../../api/client";
import { Modal } from "../../components/Modal";

export function ContextDialog({
  company,
  date,
  onApply,
  onClose,
}: {
  company: Company;
  date: string;
  onApply: (company: Company, date: string) => void;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState({ ...company });
  const [day, setDay] = useState(date);
  return (
    <Modal title="Ngữ cảnh tra cứu" onClose={onClose}>
      <p className="muted">
        Bổ sung thông tin để thử cách trợ lý xử lý từng trường hợp. Để trống nếu
        chưa biết.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          onApply(draft, day);
          onClose();
        }}
      >
        <div className="profile-form">
          <label>
            Loại hình kinh doanh
            <select
              name="business_type"
              autoComplete="off"
              value={draft.business_type || ""}
              onChange={(e) =>
                setDraft((p) => ({
                  ...p,
                  business_type: e.target.value || undefined,
                }))
              }
            >
              <option value="">Chưa xác định</option>
              <option>Doanh nghiệp</option>
              <option>Hộ kinh doanh</option>
              <option>Cá nhân kinh doanh</option>
            </select>
          </label>
          <label>
            Phương pháp tính thuế
            <select
              name="tax_method"
              autoComplete="off"
              value={draft.tax_method || ""}
              onChange={(e) =>
                setDraft((p) => ({
                  ...p,
                  tax_method: e.target.value || undefined,
                }))
              }
            >
              <option value="">Chưa xác định</option>
              <option>Khấu trừ</option>
              <option>Trực tiếp</option>
              <option>Tỷ lệ trên doanh thu</option>
            </select>
          </label>
          <label>
            Ngành nghề
            <input
              name="industry"
              autoComplete="off"
              value={draft.industry || ""}
              placeholder="Ví dụ: dịch vụ tư vấn…"
              maxLength={200}
              onChange={(e) =>
                setDraft((p) => ({
                  ...p,
                  industry: e.target.value || undefined,
                }))
              }
            />
          </label>
          <label>
            Ngày áp dụng
            <input
              name="application_date"
              type="date"
              autoComplete="off"
              value={day}
              onChange={(e) => setDay(e.target.value)}
            />
          </label>
        </div>
        <div className="modal-actions">
          <button type="button" className="button" onClick={onClose}>
            Hủy thay đổi
          </button>
          <button type="submit" className="button primary">
            Áp dụng cho câu hỏi tiếp theo
          </button>
        </div>
      </form>
    </Modal>
  );
}
