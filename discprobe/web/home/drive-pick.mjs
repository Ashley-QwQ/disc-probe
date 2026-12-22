// With more than one drive connected, the pages that burn or measure say which one they use and let it be changed.
const escape = (text) => String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/** The choice as HTML, or "" with fewer than two drives. `drives` is api.drives(): [{id, summary}]. */
export function drivePickHTML(drives, current, { label, disabled = false, id = "" } = {}) {
  if (!(drives?.length > 1)) return "";
  return `<select class="drive-pick"${id ? ` id="${escape(id)}"` : ""} aria-label="${escape(label)}"${disabled ? " disabled" : ""}>${
    drives.map((d) => `<option value="${escape(d.id)}"${d.id === current ? " selected" : ""}>${escape(d.summary)}</option>`).join("")}</select>`;
}

/** The drive a burn starts on: the one picked by hand, else the one the geometry was measured on, else the page's. */
export function burnDrive(drives, { picked = false, selected = null, measuredOn = null } = {}) {
  const find = (id) => id && drives?.find((d) => d.id.toUpperCase() === String(id).toUpperCase());
  return (picked && find(selected)) || find(measuredOn) || find(selected) || drives?.[0] || null;
}
