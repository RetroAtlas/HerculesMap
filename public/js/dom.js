export const $ = (id) => document.getElementById(id);
export const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};

const bus = new EventTarget();
export const on = (name, fn) => bus.addEventListener(name, (e) => fn(e.detail));
export const emit = (name, detail) => bus.dispatchEvent(new CustomEvent(name, { detail }));

// Whether a key is the page's to act on: neither typed into a field nor held
// with one that makes it the browser's.
export const pageKey = (e) =>
  !(e.ctrlKey || e.metaKey || e.altKey) &&
  !e.target.matches('input:not([type="checkbox"]), textarea');
