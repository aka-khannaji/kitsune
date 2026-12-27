// src/components/TrailerModal.jsx
//
// React concepts:
//   useEffect  -> adds a keydown listener for Escape and locks page scroll while
//                 the modal is open; the cleanup function undoes both
//   props      -> trailer {id, site} and onClose, nothing else
//
// The player is YouTube's privacy-enhanced embed (youtube-nocookie.com), which
// does not set tracking cookies until playback starts. The id comes from the
// catalogue API, so a title without a trailer simply never renders this.
import { useEffect } from "react";

export function TrailerModal({ trailer, title, onClose }) {
  useEffect(() => {
    function handleKey(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", handleKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  if (!trailer || trailer.site !== "youtube") return null;

  return (
    <div className="modal modal--trailer" role="dialog" aria-modal="true" aria-label={`${title} trailer`} onClick={onClose}>
      <div className="trailer" onClick={(event) => event.stopPropagation()}>
        <div className="trailer__head">
          <p>
            <strong>{title}</strong>
            <span className="muted"> · official trailer</span>
          </p>
          <button type="button" className="trailer__close" onClick={onClose} aria-label="Close trailer">
            ×
          </button>
        </div>
        <div className="trailer__frame">
          <iframe
            src={`https://www.youtube-nocookie.com/embed/${trailer.id}?autoplay=1&rel=0&modestbranding=1`}
            title={`${title} trailer`}
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        </div>
        <p className="trailer__foot muted">
          Trailer hosted by YouTube. Kitsune does not host or stream video itself.
        </p>
      </div>
    </div>
  );
}
