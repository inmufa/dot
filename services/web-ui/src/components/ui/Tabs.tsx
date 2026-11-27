"use client";
import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { useThumb } from "./Segmented";

interface Tab<T extends string> { id: T; label: ReactNode; count?: number }
interface Props<T extends string> {
  tabs: Tab<T>[];
  value: T;
  onChange: (id: T) => void;
  label: string;
  /** Prefix for tab and panel ids so a panel can use aria-labelledby. */
  idBase?: string;
}

const selectedTab = (root: HTMLElement) => root.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');

/** Capsule tabs with roving tabindex and arrow keys. A glass thumb slides under the selected tab. */
export function Tabs<T extends string>({ tabs, value, onChange, label, idBase = "tab" }: Props<T>) {
  const list = useRef<HTMLDivElement>(null);
  useThumb(list, selectedTab, `${value}|${tabs.length}`);
  const key = (e: KeyboardEvent) => {
    const i = tabs.findIndex((t) => t.id === value);
    const n = e.key === "ArrowRight" ? (i + 1) % tabs.length : e.key === "ArrowLeft" ? (i + tabs.length - 1) % tabs.length : e.key === "Home" ? 0 : e.key === "End" ? tabs.length - 1 : -1;
    if (n < 0) return;
    e.preventDefault();
    const t = tabs[n];
    if (t) onChange(t.id);
    list.current?.querySelectorAll<HTMLElement>('[role="tab"]')[n]?.focus();
  };
  return (
    // eslint-disable-next-line jsx-a11y/interactive-supports-focus -- tabs inside are focusable
    <div ref={list} className="tabs" role="tablist" aria-label={label} onKeyDown={key}>
      <span className="ind" aria-hidden />
      {tabs.map((t) => (
        <button key={t.id} type="button" role="tab" id={`${idBase}-${t.id}`} aria-selected={t.id === value} aria-controls={`${idBase}-${t.id}-panel`} tabIndex={t.id === value ? 0 : -1} className="tab" onClick={() => onChange(t.id)}>
          {t.label}
          {t.count != null && <span className="tab-count">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}
