"use client";

// motion.tsx
// Job of this file: the two small animation helpers of the whole app (no animation library).
//   <Reveal>    fades an element in and slides it in from the bottom, left or right the first time it
//               scrolls into view. It animates once. Use `from` to alternate left and right for blocks
//               side by side, and `delay` (use stagger()) to make a row of items follow each other.
//   <CountUp>   a number that counts up from 0 to its value once, when it first appears.
// Both only move transform and opacity, last 450 ms or less, and do nothing for people who asked for
// less motion (the CSS in globals.css shows everything at once then).
// Content is never stuck hidden: with JavaScript off nothing is hidden; if the page does not start in
// 3 seconds layout.tsx shows everything; and if the browser has no IntersectionObserver the element is
// shown at once. The elements are changed through plain HTML attributes (data-in, data-done), so a
// list of hundreds of product cards does not make hundreds of React updates.

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

type Tag = "div" | "section" | "article" | "li" | "ul" | "header" | "aside" | "main";
export type RevealFrom = "bottom" | "left" | "right" | "none";

/** How long one reveal takes (keep in step with globals.css), plus a little extra, in ms. */
const REVEAL_MS = 450 + 100;

// One observer for every element on the page
let observer: IntersectionObserver | null = null;
const waiting = new Map<Element, () => void>();
// True once the browser has delivered any answer at all. If it has not within 3 seconds of the
// first element, the observer is not working here, so everything is shown (see watch below).
let observerAnswered = false;
let safetyNet: number | undefined;

function watch(element: Element, onVisible: () => void): () => void {
  if (typeof IntersectionObserver === "undefined") {
    const frame = requestAnimationFrame(onVisible);
    return () => cancelAnimationFrame(frame);
  }
  observer ??= new IntersectionObserver(
    (entries) => {
      observerAnswered = true;
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const callback = waiting.get(entry.target);
        waiting.delete(entry.target);
        observer?.unobserve(entry.target);
        callback?.();
      }
    },
    // A little before the very bottom edge, so things do not appear under the phone's bottom bar
    { rootMargin: "0px 0px -6% 0px", threshold: 0 },
  );
  waiting.set(element, onVisible);
  observer.observe(element);
  safetyNet ??= window.setTimeout(() => {
    if (!observerAnswered && waiting.size > 0) document.documentElement.classList.add("hk-failsafe");
  }, 3000);
  return () => {
    waiting.delete(element);
    observer?.unobserve(element);
  };
}

/** True when the person asked for less motion. */
function reducedMotion(): boolean {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** The delay for the item at `index` in a row or grid: 50 ms apart, but never more than `max` items in a row. */
export function stagger(index: number, max = 6): number {
  return (index % max) * 50;
}

export function Reveal({
  as: Tag = "div",
  from = "bottom",
  delay = 0,
  className,
  style,
  children,
  ...rest
}: {
  as?: Tag;
  from?: RevealFrom;
  /** Milliseconds to wait after the element comes into view (see stagger). */
  delay?: number;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
  id?: string;
  role?: string;
  "aria-label"?: string;
  "aria-labelledby"?: string;
}) {
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    // The page has started: layout.tsx's 3 second safety net is not needed any more
    document.documentElement.classList.add("hk-ready");
    const element = ref.current;
    if (!element) return;
    let timer: number | undefined;
    const stop = watch(element, () => {
      element.setAttribute("data-in", "");
      // When the animation is over, the reveal rule is dropped so the element's own hover effects work
      timer = window.setTimeout(() => element.setAttribute("data-done", ""), REVEAL_MS + delay);
    });
    return () => {
      stop();
      window.clearTimeout(timer);
    };
  }, [delay]);

  const Component = Tag as "div";
  return (
    <Component
      ref={ref as React.RefObject<HTMLDivElement>}
      data-reveal=""
      data-from={from}
      className={className}
      style={delay ? ({ ...style, "--reveal-delay": `${delay}ms` } as CSSProperties) : style}
      {...rest}
    >
      {children}
    </Component>
  );
}

/**
 * A number that counts up from 0 once, when it first comes into view. Later changes of `value`
 * show the new number at once. `format` turns the number into text (for example into rupees).
 * The real value is what the server render and a person who wants less motion see.
 */
export function CountUp({ value, format = (n) => String(Math.round(n)), duration = 500 }: { value: number; format?: (n: number) => string; duration?: number }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [shown, setShown] = useState<number | null>(null);
  const played = useRef(false);

  useEffect(() => {
    const element = ref.current;
    if (!element || played.current || reducedMotion() || value === 0) return;
    let frame = 0;
    // If it does not come into view soon, nothing is lost: the real value is shown (see below)
    const stop = watch(element, () => {
      played.current = true;
      const start = performance.now();
      const tick = (now: number) => {
        const progress = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - progress, 3);
        setShown(progress >= 1 ? null : value * eased);
        if (progress < 1) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    });
    return () => {
      stop();
      cancelAnimationFrame(frame);
      setShown(null); // a new value (or a stopped count) shows the real number
    };
  }, [value, duration]);

  return <span ref={ref}>{format(shown ?? value)}</span>;
}
