// src/components/CommentItem.jsx
//
// React concepts: props only, plus a pure helper (relativeTime) from utils.
import { initials, relativeTime } from "../utils/format";

export function CommentItem({ comment, fresh }) {
  return (
    <article className={fresh ? "comment comment--fresh" : "comment"}>
      <span className="avatar avatar--small" style={{ background: comment.user.accent }}>
        {initials(comment.user.display_name)}
      </span>
      <div className="comment__body">
        <p className="comment__head">
          <strong>{comment.user.display_name}</strong>
          <span className="muted">@{comment.user.username}</span>
          <span className="muted">· {relativeTime(comment.created_at)}</span>
          {fresh && <span className="pill pill--new">just now</span>}
        </p>
        <p className="comment__text">{comment.body}</p>
      </div>
    </article>
  );
}
