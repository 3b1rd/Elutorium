// Only return a boolean. Never send field contents to the parent.
export class ElutoriumGuardChild extends JSWindowActorChild {
  receiveMessage() {
    const doc = this.document;
    if (!doc || doc.readyState !== "complete" || doc.designMode === "on") return false;
    for (const el of doc.querySelectorAll("input,textarea,select,[contenteditable],audio,video")) {
      if (el.isContentEditable || el.matches("audio,video") && !el.paused && !el.ended) return false;
      if (el.matches("input") && (el.type === "checkbox" || el.type === "radio")) {
        // With no value attribute Gecko returns "on", but defaultValue is "".
        // Only checkedness represents a user edit on these controls.
        if (el.checked === el.defaultChecked) continue;
        // A standalone disclosure can stay open without pinning the tab.
        // Keep named controls and all form owners protected, including form=.
        const menu = el.type === "checkbox" && !el.form && !el.name &&
          (el.matches('[role="button"][aria-haspopup]') ||
           /(?:^|[-_ ])(?:nav|menu|navigation)[-_](?:toggle|checkbox)(?:$|[-_ ])/i.test(el.id+" "+el.className));
        if (!menu) return false;
        continue;
      }
      if (el.matches("input,textarea") && el.value !== el.defaultValue) return false;
      if (el.matches("select") && Array.from(el.options).some(o=>o.selected !== o.defaultSelected)) return false;
    }
    return true;
  }
}
