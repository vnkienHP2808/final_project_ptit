import React from 'react';
import { Icon } from '../core/Icon.jsx';
import { StatusBadge } from '../core/StatusBadge.jsx';
import { IconButton } from '../core/IconButton.jsx';
import { CitationList } from './CitationList.jsx';
export function AIMessage({ role = 'assistant', author, time, status, citations, onCitation, children, extra, feedback = true, onFeedback }) {
  if (role === 'user') {
    return (
      <article className="sb-msg sb-msg--user">
        <div className="sb-msg__meta"><span className="sb-msg__who">{author || 'Anh/chị'}</span>{time && <span className="sb-num">{time}</span>}</div>
        <div className="sb-msg__bubble">{children}</div>
      </article>
    );
  }
  return (
    <article className="sb-msg sb-msg--assistant">
      <div className="sb-msg__meta"><span className="sb-msg__who"><span className="sb-msg__who-mark"><Icon name="robot" /></span>{author || 'Trợ lý AI'}</span>{time && <span className="sb-msg__time">{time}</span>}</div>
      <div className="sb-msg__bubble">
        {children && <div className="sb-msg__answer">{children}</div>}
        {extra}
        {citations && citations.length > 0 && <CitationList citations={citations} onOpen={onCitation} />}
        {(status || feedback) && (
          <div className="sb-msg__foot">
            {status && <StatusBadge kind="ai" status={status} size="sm" />}
            {feedback && <span className="sb-msg__feedback">
              <IconButton icon="copy" label="Sao chép" size="sm" />
              <IconButton icon="check-circle" label="Đúng / Hữu ích" size="sm" onClick={() => onFeedback && onFeedback(true)} />
              <IconButton icon="exclamation-circle" label="Cần xem lại" size="sm" onClick={() => onFeedback && onFeedback(false)} />
            </span>}
          </div>
        )}
      </div>
    </article>
  );
}
