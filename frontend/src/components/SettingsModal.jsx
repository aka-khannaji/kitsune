// src/components/SettingsModal.jsx
//
// Settings, as one modal with a tab rail.
//
// The rule this screen follows: every control here does something, and every
// panel that cannot do anything says why. The reference has seven tabs; two of
// them (Servers, Febbox) are about third-party streams and a pasted session
// cookie, and neither is something this site does. So instead of a Servers tab
// there is a Streaming tab that explains where the video actually is, and there
// is no Febbox tab at all.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { InstallButton } from "./InstallButton";
import { DEFAULTS, readPrefs, writePrefs } from "../settings/prefs";

function Toggle({ label, note, checked, onChange }) {
  return (
    <label className="setting">
      <span className="setting__text">
        <strong>{label}</strong>
        {note && <small>{note}</small>}
      </span>
      <span className={`switch${checked ? " switch--on" : ""}`}>
        <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} />
        <span className="switch__track" aria-hidden="true">
          <span className="switch__dot" />
        </span>
      </span>
    </label>
  );
}

function Choice({ label, note, value, options, onChange }) {
  return (
    <div className="setting setting--stack">
      <span className="setting__text">
        <strong>{label}</strong>
        {note && <small>{note}</small>}
      </span>
      <div className="segmented" role="group" aria-label={label}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={value === option.value}
            className={value === option.value ? "segmented__item segmented__item--on" : "segmented__item"}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}

const TABS = [
  { key: "appearance", label: "Appearance" },
  { key: "playback", label: "Playback" },
  { key: "streaming", label: "Streaming" },
  { key: "subtitles", label: "Subtitles" },
  { key: "devices", label: "Devices" },
  { key: "legal", label: "Legal" },
];

export function SettingsModal({ onClose }) {
  const [tab, setTab] = useState("appearance");
  const [prefs, setPrefs] = useState(readPrefs);
  const closeRef = useRef(null);

  // Escape closes, the page behind holds still, and focus goes back to whatever
  // opened this, the same contract as the old trailer dialog.
  useEffect(() => {
    const opener = document.activeElement;
    function onKey(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      if (opener instanceof HTMLElement) opener.focus({ preventScroll: true });
    };
  }, [onClose]);

  function update(patch) {
    setPrefs(writePrefs(patch));
  }

  const dialog = (
    <div className="modal modal--settings" role="dialog" aria-modal="true" aria-label="Settings" onClick={onClose}>
      <div className="settings" onClick={(event) => event.stopPropagation()}>
        <header className="settings__head">
          <h2>Settings</h2>
          <button type="button" className="settings__close" onClick={onClose} aria-label="Close settings" ref={closeRef}>
            ×
          </button>
        </header>

        <div className="settings__body">
          <nav className="settings__tabs" aria-label="Settings sections">
            {TABS.map((entry) => (
              <button
                key={entry.key}
                type="button"
                className={tab === entry.key ? "settings__tab settings__tab--on" : "settings__tab"}
                aria-current={tab === entry.key ? "true" : undefined}
                onClick={() => setTab(entry.key)}
              >
                {entry.label}
              </button>
            ))}
          </nav>

          <div className="settings__panel">
            {tab === "appearance" && (
              <>
                <Toggle
                  label="Reduce motion"
                  note="Turns off the page cross-fade, the card tilt and the hero drift."
                  checked={prefs.reduceMotion}
                  onChange={(value) => update({ reduceMotion: value })}
                />
                <Choice
                  label="Rail card size"
                  note="How much of a row fits on screen at once."
                  value={prefs.cardSize}
                  options={[
                    { value: "comfortable", label: "Comfortable" },
                    { value: "compact", label: "Compact" },
                  ]}
                  onChange={(value) => update({ cardSize: value })}
                />
                <p className="settings__note">
                  Kitsune has one theme: the dark shell you are looking at. A light theme is not
                  built, so there is no switch for it here.
                </p>
              </>
            )}

            {tab === "playback" && (
              <>
                <Toggle
                  label="Start the trailer on arrival"
                  note="Off by default. When on, opening a trailer page begins playing instead of waiting for a tap."
                  checked={prefs.autoplayTrailer}
                  onChange={(value) => update({ autoplayTrailer: value })}
                />
                <p className="settings__note">
                  Playback here means the official trailer. Kitsune hosts no video, so there is no
                  quality, no audio track and no resume point to set.
                </p>
              </>
            )}

            {tab === "streaming" && (
              <div className="settings__prose">
                <p>
                  There is no server list because there are no servers. Kitsune does not stream
                  anything: every title page lists the official services that carry it in India, and
                  each of those links goes to the provider's own page.
                </p>
                <p>
                  The trailer you can play is the official YouTube trailer the catalogue provides.
                  Nothing else on this site plays video, and nothing here will point you at a mirror,
                  a torrent or an unofficial stream.
                </p>
              </div>
            )}

            {tab === "subtitles" && (
              <div className="settings__prose">
                <p>
                  There are no subtitle settings, because Kitsune has no player to apply them to.
                  Subtitles come from whichever streaming service you watch the show on.
                </p>
              </div>
            )}

            {tab === "devices" && (
              <div className="settings__prose">
                <p>
                  Kitsune is a website and an installable app. There is no TV app and no device list
                  to manage, so this panel can only do one thing: put the app on this device.
                </p>
                <InstallButton />
                <p className="settings__note">
                  Your list, ratings and history follow your account, so signing in on another device
                  brings them with you.
                </p>
              </div>
            )}

            {tab === "legal" && (
              <div className="settings__prose">
                <p>
                  Catalogue data from AniList. Streaming availability by JustWatch, India region.
                  Trailers are hosted by YouTube.
                </p>
                <p>
                  Kitsune is not affiliated with any studio, platform or service named on this site,
                  and does not host or stream video itself.
                </p>
                <p className="settings__note">
                  Every watch link goes to the provider's own page. Streaming service names appear as
                  text only: their logos are their trademarks, not ours to use.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );

  return typeof document === "undefined" ? dialog : createPortal(dialog, document.body);
}

export { DEFAULTS };
