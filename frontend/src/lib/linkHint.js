// A hint belongs to the field above it, and a screen reader has to know that.
//
// The kit's fields carry their label themselves but not the sentence under them: in this panel the
// hint is a paragraph of its own, so the control and its explanation were two unrelated things to a
// reader. This action gives the paragraph an id and points the control above at it. A hint that no
// field follows is left alone, so it can be used on every hint without thinking.

let counter = 0;

const CONTROL = 'input, textarea, select, [role="combobox"], button[aria-haspopup]';

/** The field this paragraph explains: the nearest element above it that holds a control. */
function fieldOf(node) {
  for (let el = node.previousElementSibling; el; el = el.previousElementSibling) {
    if (el.matches(CONTROL)) return el;
    const inner = el.querySelector?.(CONTROL);
    if (inner) return inner;
    // Another hint between this one and the field is not a field: keep walking up.
    if (!el.classList?.contains('hint')) break;
  }
  return null;
}

export function linkHint(node) {
  const control = fieldOf(node);
  if (!control) return {};
  const id = `hint-${++counter}`;
  node.id = id;
  const before = control.getAttribute('aria-describedby');
  control.setAttribute('aria-describedby', before ? `${before} ${id}` : id);
  return {
    destroy() {
      const now = control.getAttribute('aria-describedby') || '';
      const left = now.split(/\s+/).filter((part) => part && part !== id).join(' ');
      if (left) control.setAttribute('aria-describedby', left);
      else control.removeAttribute('aria-describedby');
      node.removeAttribute('id');
    },
  };
}
