import { Fragment } from "react";

// Liquid Glass refraction, referenced as backdrop-filter: url(#lg-refract) on Chromium only
// (glass.css gates it behind data-refract). The map is neutral grey in the middle and ramps at
// the edges (R = x, B = y), so the backdrop bends inward at the rim like a thick lens.
const MAP =
  "data:image/svg+xml," +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" preserveAspectRatio="none">` +
      `<defs><linearGradient id="x" x2="1"><stop offset="0" stop-color="#f00"/><stop offset="1" stop-color="#000"/></linearGradient>` +
      `<linearGradient id="y" x2="0" y2="1"><stop offset="0" stop-color="#00f"/><stop offset="1" stop-color="#000"/></linearGradient>` +
      `<filter id="b" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3.5"/></filter></defs>` +
      `<rect width="100" height="100" fill="url(#x)"/>` +
      `<rect width="100" height="100" fill="url(#y)" style="mix-blend-mode:screen"/>` +
      `<rect x="7" y="9" width="86" height="82" rx="30" fill="#808080" filter="url(#b)"/></svg>`,
  );

// per-channel scale, in bounding-box units: a slight red/blue split reads as glass dispersion
const SPLIT: [string, number, string][] = [
  ["r", 0.15, "1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0"],
  ["g", 0.14, "0 0 0 0 0  0 1 0 0 0  0 0 0 0 0  0 0 0 1 0"],
  ["b", 0.13, "0 0 0 0 0  0 0 0 0 0  0 0 1 0 0  0 0 0 1 0"],
];

export function GlassFilter() {
  return (
    <svg className="lg-defs" aria-hidden="true" focusable="false">
      <filter id="lg-refract" x="0" y="0" width="1" height="1" primitiveUnits="objectBoundingBox" colorInterpolationFilters="sRGB">
        <feImage href={MAP} x="0" y="0" width="1" height="1" preserveAspectRatio="none" result="map" />
        {SPLIT.map(([c, scale, m]) => (
          <Fragment key={c}>
            <feDisplacementMap in="SourceGraphic" in2="map" scale={scale} xChannelSelector="R" yChannelSelector="B" result={`d${c}`} />
            <feColorMatrix in={`d${c}`} type="matrix" values={m} result={c} />
          </Fragment>
        ))}
        <feBlend in="r" in2="g" mode="screen" result="rg" />
        <feBlend in="rg" in2="b" mode="screen" />
      </filter>
    </svg>
  );
}
