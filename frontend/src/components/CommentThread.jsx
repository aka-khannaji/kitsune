// src/components/CommentThread.jsx
//
// React concepts:
//   props      -> comments array + the callbacks (post, open auth)
//   conditional rendering -> empty state vs list
//   .map + key -> React needs a stable key per list item
import { CommentForm } from "./CommentForm";
import { CommentItem } from "./CommentItem";

export function CommentThread({ comments, watchers, connected, onPost, signedIn, onNeedAuth }) {
  return (
    <section className="panel thread">
      <header className="thread__head">
        <div>
          <h2>Episode talk</h2>
          <p className="muted">
            {comments.length} {comments.length === 1 ? "comment" : "comments"} · newest first
          </p>
        </div>
        <span className={connected ? "live-badge" : "live-badge live-badge--off"}>
          <span className="live-badge__dot" />
          {connected ? `${watchers} watching live` : "reconnecting"}
        </span>
      </header>

      <CommentForm onSubmit={onPost} signedIn={signedIn} onNeedAuth={onNeedAuth} />

      {comments.length === 0 ? (
        <p className="muted thread__empty">No comments yet. Start the thread.</p>
      ) : (
        <div className="thread__list">
          {comments.map((comment, index) => (
            <CommentItem key={comment.id} comment={comment} fresh={index === 0 && comment.fresh} />
          ))}
        </div>
      )}
    </section>
  );
}
