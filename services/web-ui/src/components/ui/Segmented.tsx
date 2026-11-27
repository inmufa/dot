"use client";
import { useId, useLayoutEffect, useRef, type ReactNode, type RefObject } from "react";

interface Option<T extends string> { value: T; label: ReactNode; title?: string; disabled?: boolean }
interface Props<T extends string> { value: T; onChange: (v: T) => void; options: Option<T>[]; label: string; size?: "sm" | "md" }

/** Sliding thumb: sets --thumb-x/--thumb-w on the track from the active item; data-move flips per change so the stretch replays. */
export function useThumb(ref: RefObject<HTMLElement | null>, find: (root: HTMLElement) => HTMLElement | null, key: unknown) {
  const prev = useRef(key);
  useLayoutEffect(() => {
    const root = ref.current;
    if (!root) return;
    const measure = () => {
      const el = find(root);
      root.style.setProperty("--thumb-x", `${el ? el.offsetLeft : 0}px`);
      root.style.setProperty("--thumb-w", `${el ? el.offsetWidth : 0}px`);
    };
    measure();
    if (prev.current !== key) {
      prev.current = key;
      root.dataset.move = root.dataset.move === "a" ? "b" : "a";
    }
    // transitions only after the first paint, so the thumb does not slide in from 0
    const raf = requestAnimationFrame(() => { root.dataset.thumb = "ready"; });
    const ro = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    if (ro) {
      ro.observe(root);
      // skip the thumb itself: it resizes every frame while moving
      for (const c of Array.from(root.children)) if (!c.hasAttribute("aria-hidden")) ro.observe(c);
    }
    return () => { cancelAnimationFrame(raf); ro?.disconnect(); };
  }, [ref, find, key]);
}

const checkedLabel = (root: HTMLElement) => root.querySelector("input:checked")?.closest("label") ?? null;

/** Native radio group styled as a segmented control; a glass thumb slides to the selected segment. */
export function Segmented<T extends string>({ value, onChange, options, label, size = "md" }: Props<T>) {
  const name = useId();
  const track = useRef<HTMLDivElement>(null);
  useThumb(track, checkedLabel, `${value}|${options.length}`);
  return (
    <div ref={track} className="seg" role="radiogroup" aria-label={label} data-size={size}>
      <span className="seg-thumb" aria-hidden />
      {options.map((o) => (
        <label key={o.value} title={o.title} data-disabled={o.disabled || undefined}>
          <input type="radio" name={name} value={o.value} checked={value === o.value} disabled={o.disabled} onChange={() => onChange(o.value)} />
          <span>{o.label}</span>
        </label>
      ))}
    </div>
  );
}
