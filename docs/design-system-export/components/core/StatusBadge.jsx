import React from 'react';
import { Badge } from './Badge.jsx';

// Labels and tones mirror the *_STATUS_META maps in the SmallBiz frontend.
const MAP = {
  invoice: { DRAFT: ['Chờ thanh toán', 'warning'], COMPLETED: ['Hoàn tất', 'success'], CANCELLED: ['Đã hủy', 'danger'] },
  payment: { CASH: ['Tiền mặt', 'neutral'], TRANSFER: ['Chuyển khoản', 'info'] },
  stocktake: { DRAFT: ['Nháp', 'neutral'], PENDING_APPROVAL: ['Chờ duyệt', 'warning'], APPROVED: ['Đã duyệt', 'success'], REJECTED: ['Bị từ chối', 'danger'] },
  bank: { UNMATCHED: ['Chờ đối soát', 'warning'], MATCHED: ['Đã khớp', 'success'], AMOUNT_MISMATCH: ['Lệch số tiền', 'attention'], NEEDS_REFUND: ['Cần hoàn tiền', 'danger'], REFUNDED: ['Đã hoàn tiền', 'info'] },
  purchase: { DRAFT: ['Nháp', 'neutral'], UNPAID: ['Chưa thanh toán', 'warning'], PARTIAL: ['Thanh toán một phần', 'attention'], PAID: ['Đã thanh toán', 'success'], CANCELLED: ['Đã hủy', 'danger'] },
  leave: { PENDING: ['Chờ duyệt', 'warning'], APPROVED: ['Đã duyệt', 'success'], REJECTED: ['Từ chối', 'danger'], CANCELLED: ['Đã hủy', 'neutral'] },
  stock: { IN_STOCK: ['Còn hàng', 'success'], LOW: ['Sắp hết', 'warning'], OUT: ['Hết hàng', 'danger'] },
  ai: { answered: ['Đã trả lời', 'success'], needs_clarification: ['Cần bổ sung', 'warning'], insufficient_evidence: ['Chưa đủ nguồn', 'neutral'], out_of_scope: ['Ngoài phạm vi', 'neutral'], error: ['Có lỗi', 'danger'] }
};

export function StatusBadge({ kind, status, size, label }) {
  const entry = (MAP[kind] || {})[status] || [status, 'neutral'];
  return <Badge tone={entry[1]} size={size}>{label || entry[0]}</Badge>;
}
StatusBadge.map = MAP;
