"use client";
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { Markdown } from "@/components/chat/Markdown";
import { Entry } from "@/components/ui";
import { useApp } from "@/lib/state/app";
import type { Item } from "@/lib/stream/reducer";
import type { ActivityGroup } from "@/lib/stream/turns";
import { SubagentLine } from "./SubagentLine";
import { duration, ToolStep } from "./Steps";
import { Thinking } from "./Thinking";
import "./ActivityBlock.css";

// Read-only lookups whose failures are noise, not signal: hide them from the step list.
const HIDE_ON_FAIL = new Set(["WebFetch", "WebSearch", "ImageSearch"]);

/** Collapsible group of a turn's tool steps, always on the log rail. */
export function ActivityBlock({ group, i = 0, time }: { group: ActivityGroup; i?: number; time?: React.ReactNode }) {
  const { settings } = useApp();
  const [open, setOpen] = useState<boolean | null>(null);
  const expanded = open ?? (settings.verbose || group.needsYou);
  const took = duration(group.ms ?? undefined);
  const steps = `${group.steps} ${group.steps === 1 ? "step" : "steps"}`;
  const label = `worked${took ? ` ${took}` : ""} · ${steps}`;
  if (group.steps === 0) return null;
  // while the turn runs, the live line is the header and shows these steps under itself
  if (group.live) return null;
  const head = (
    <button type="button" className="activity-head press" aria-expanded={expanded} onClick={() => setOpen(!expanded)}>
      <span className="act-label rec">{label}</span>
      <ChevronRight size={14} aria-hidden className="chev" />
    </button>
  );
  return (
    <section className="activity" data-needs={group.needsYou} aria-label="Activity">
      <Entry time={time} i={i} className="e-group">
        {head}
      </Entry>
      {expanded && <ActivityItems items={group.items} />}
    </section>
  );
}

/** A turn's steps and notes as log entries; used by the finished block and the live line. */
export function ActivityItems({ items }: { items: Item[] }) {
  let n = 0;
  return (
    <>
      {items.map((it) => {
        switch (it.kind) {
          case "tool":
            if (it.status === "error" && HIDE_ON_FAIL.has(it.name)) return null;
            return <ToolStep key={it.id} tool={it} i={Math.min(n, 6)} n={++n} />;
          case "subagent":
            return (
              <Entry key={it.id} time={String(++n).padStart(2, "0")} i={Math.min(n, 6)} className="e-step">
                <SubagentLine sub={it} />
              </Entry>
            );
          case "assistant":
            return it.thinking || it.text ? (
              <Entry key={it.id} time="" className="e-step e-note">
                <div className="act-text">
                  {it.thinking && <Thinking text={it.thinking} live={it.streaming && !it.text && it.thinkMs === undefined} startedAt={it.thinkStartedAt} ms={it.thinkMs} />}
                  {it.text && <Markdown text={it.text} settled={!it.streaming} />}
                </div>
              </Entry>
            ) : null;
          default:
            return null;
        }
      })}
    </>
  );
}
