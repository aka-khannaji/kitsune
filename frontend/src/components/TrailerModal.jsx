// src/components/TrailerModal.jsx
//
// Our own player around an official YouTube trailer.
//
//   useEffect  -> Escape closes, page scroll locks while open, and the focus
//                 goes back to whatever opened the dialog when it closes
//   useRef     -> the iframe, so our play/pause chrome can talk to it with the
//                 YouTube postMessage API instead of loading their player script
//
// Nothing plays until the person taps play: the frame shows the catalogue's own
// poster first, and the video is only mounted on that tap, muted. The id comes
// from the catalogue API, which trims it; a title with no usable trailer says so
// rather than opening an empty box.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

function isPlayable(trailer) {
  return Boolean(trailer && trailer.site === "youtube" && String(trailer.id || "").trim());
}

export function TrailerModal({ trailer, title, year, poster, onClose }) {
  const frameRef = useRef(null);
  const [started, setStarted] = useState(false);
  const [paused, setPaused] = useState(false);
  const closeRef = useRef(null);
  const playable = isPlayable(trailer);

  useEffect(() => {
    const opener = document.activeElement;
    function handleKey(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();
    return () => {
      window.removeEventListener("keydown", handleKey);
      document.body.style.overflow = "";
      // Closing returns to the page exactly where it was.
      if (opener instanceof HTMLElement) opener.focus({ preventScroll: true });
    };
  }, [onClose]);

  function command(func) {
    const frame = frameRef.current;
    if (!frame || !frame.contentWindow) return;
    frame.contentWindow.postMessage(JSON.stringify({ event: "command", func, args: [] }), "*");
  }

  function toggle() {
    if (!started) {
      setStarted(true);
      setPaused(false);
      return;
    }
    if (paused) {
      command("playVideo");
      setPaused(false);
    } else {
      command("pauseVideo");
      setPaused(true);
    }
  }

  const dialog = (
    <div
      className="modal modal--trailer"
      role="dialog"
      aria-modal="true"
      aria-label={`${title} trailer`}
      onClick={onClose}
    >
      <div className="trailer" onClick={(event) => event.stopPropagation()}>
        <div className="trailer__head">
          <p className="trailer__title">
            <strong>{title}</strong>
            {year ? <span className="muted"> · {year}</span> : null}
            <span className="muted"> · official trailer</span>
          </p>
          <button
            type="button"
            className="trailer__close"
            onClick={onClose}
            aria-label="Close trailer"
            ref={closeRef}
          >
            ×
          </button>
        </div>

        {playable ? (
          <div className={`trailer__frame${started ? " trailer__frame--playing" : ""}`}>
            {started ? (
              <iframe
                ref={frameRef}
                src={`https://www.youtube-nocookie.com/embed/${encodeURIComponent(
                  String(trailer.id).trim(),
                )}?autoplay=1&mute=1&controls=0&rel=0&modestbranding=1&playsinline=1&enablejsapi=1`}
                title={`${title} trailer`}
                allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                allowFullScreen
              />
            ) : (
              <button type="button" className="trailer__poster" onClick={toggle} aria-label={`Play the ${title} trailer`}>
                {poster ? <img src={poster} alt="" /> : null}
                <span className="trailer__play" aria-hidden="true">
                  <svg viewBox="0 0 24 24">
                    <path d="M8 5l12 7-12 7z" fill="currentColor" />
                  </svg>
                </span>
                <span className="trailer__caption">Play trailer</span>
              </button>
            )}

          </div>
        ) : null}

        {playable ? (
          <div className="trailer__chrome">
            <button type="button" className="trailer__control" onClick={toggle}>
                {!started || paused ? (
                  <>
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M8 5l12 7-12 7z" fill="currentColor" />
                    </svg>
                    {started ? "Play" : "Play trailer"}
                  </>
                ) : (
                  <>
                    <svg viewBox="0 0 24 24" aria-hidden="true">
                      <path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor" />
                    </svg>
                    Pause
                  </>
                )}
              </button>
            <span className="trailer__sound muted">{started ? "Sound is off - turn it on in the player" : "Starts with sound off"}</span>
          </div>
        ) : (
          <div className="trailer__empty">
            <p>No trailer for this title yet.</p>
            <p className="muted">We only link trailers the catalogue actually has.</p>
          </div>
        )}

        <p className="trailer__foot muted">
          Trailer hosted by YouTube. Kitsune does not host or stream video itself.
        </p>
      </div>
    </div>
  );

  // A page container with a transform would otherwise become the containing
  // block for `position: fixed` and the overlay would sit inside the page.
  return typeof document === "undefined" ? dialog : createPortal(dialog, document.body);
}
