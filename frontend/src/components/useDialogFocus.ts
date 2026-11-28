import { useEffect, useRef } from "react";

export function useDialogFocus(close: () => void) {
  const dialog = useRef<HTMLDivElement>(null);
  const onClose = useRef(close);
  onClose.current = close;
  useEffect(() => {
    const previous = document.activeElement;
    const node = dialog.current;
    const buttons = () => Array.from(node?.querySelectorAll<HTMLButtonElement>("button:not(:disabled)") || []);
    buttons()[0]?.focus();
    const keydown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {event.preventDefault(); onClose.current(); return;}
      if (event.key !== "Tab") return;
      const items = buttons();
      const first = items[0], last = items[items.length-1];
      if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last?.focus();}
      if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first?.focus();}
    };
    node?.addEventListener("keydown",keydown);
    return () => {node?.removeEventListener("keydown",keydown); if(previous instanceof HTMLElement) previous.focus();};
  }, []);
  return dialog;
}
