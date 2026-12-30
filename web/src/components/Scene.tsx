import { useEffect, useRef } from "react";

/** The background: a village under the Sahyadri hills in the evening. Drawn in code, so it needs no photo. */

const WIDTH = 1600;
const HEIGHT = 900;

/** The same "random" numbers every time, so that the picture never changes. */
function random(seed: number) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

/** Flat tops and steep sides, like the Sahyadri. */
function hills(seed: number, base: number, height: number, flat: number) {
  const next = random(seed);
  let x = -80;
  let path = `M-80 ${HEIGHT} L-80 ${base}`;
  while (x < WIDTH + 80) {
    const top = base - height * (0.35 + next() * 0.65);
    const slope = 60 + next() * 90;
    const wide = flat * (0.3 + next());
    path += ` L${x + slope * 0.6} ${(top + base) / 2 + next() * 20} L${x + slope} ${top}`;
    path += ` L${x + slope + wide} ${top + next() * 14} L${x + slope + wide + 40} ${(top + base) / 2}`;
    x += slope + wide + 60 + next() * 80;
    path += ` L${x} ${base - next() * height * 0.25}`;
  }
  return `${path} L${WIDTH + 80} ${HEIGHT} Z`;
}

const FAR = hills(11, 560, 210, 120);
const MIDDLE = hills(47, 640, 170, 160);
const NEAR = hills(83, 720, 110, 220);

const houses = (() => {
  const next = random(29);
  const list = [];
  for (let x = -40; x < WIDTH + 40; x += 62 + next() * 60) {
    if (x > 1110 && x < 1390) continue;  // room for the patpedhi
    const w = 48 + next() * 42;
    list.push({ x, w, h: 34 + next() * 30, roof: 16 + next() * 14, y: 806 + next() * 14, lit: next() > 0.35 });
  }
  return list;
})();

const stars = (() => {
  const next = random(5);
  return Array.from({ length: 60 }, () => ({ x: next() * WIDTH, y: next() * 330, r: 0.6 + next() * 1.1, light: 0.4 + next() * 0.6 }));
})();

const layer = {
  viewBox: `0 0 ${WIDTH} ${HEIGHT}`,
  preserveAspectRatio: "xMidYMax slice",
  className: "layer",
};
const depth = (value: number) => ({ "--depth": value }) as React.CSSProperties;

export default function Scene() {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const move = (event: PointerEvent) =>
      box.current?.style.setProperty("--x", (0.5 - event.clientX / window.innerWidth).toFixed(3));
    const scroll = () =>
      box.current?.style.setProperty("--y", Math.min(window.scrollY / window.innerHeight, 2).toFixed(3));
    window.addEventListener("pointermove", move, { passive: true });
    window.addEventListener("scroll", scroll, { passive: true });
    return () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("scroll", scroll);
    };
  }, []);

  return (
    <div ref={box} className="fixed inset-0 -z-10 overflow-hidden bg-slate-950" aria-hidden="true">
      <svg {...layer} style={depth(4)}>
        <defs>
          <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#0b1730" />
            <stop offset="0.35" stopColor="#263b63" />
            <stop offset="0.52" stopColor="#8a5a6b" />
            <stop offset="0.64" stopColor="#e08a55" />
            <stop offset="0.74" stopColor="#f8c27a" />
          </linearGradient>
          <radialGradient id="glow">
            <stop offset="0" stopColor="#ffe9b8" stopOpacity="0.95" />
            <stop offset="0.25" stopColor="#fdba74" stopOpacity="0.55" />
            <stop offset="1" stopColor="#fdba74" stopOpacity="0" />
          </radialGradient>
        </defs>
        <rect width={WIDTH} height={HEIGHT} fill="url(#sky)" />
        {stars.map((star, i) => (
          <circle key={i} cx={star.x} cy={star.y} r={star.r} fill="#fff" opacity={star.light} />
        ))}
        <circle cx="1060" cy="500" r="330" fill="url(#glow)" />
        <circle cx="1060" cy="500" r="46" fill="#ffedc2" />
      </svg>

      <svg {...layer} style={depth(14)}>
        <defs>
          <linearGradient id="far" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#6b5b7b" />
            <stop offset="1" stopColor="#b98a80" />
          </linearGradient>
        </defs>
        <path d={FAR} fill="url(#far)" />
      </svg>

      <svg {...layer} style={depth(26)}>
        <defs>
          <linearGradient id="middle" gradientUnits="userSpaceOnUse" x1="0" y1="450" x2="0" y2="720">
            <stop offset="0" stopColor="#2f4a5f" />
            <stop offset="1" stopColor="#5b7a78" />
          </linearGradient>
        </defs>
        <path d={MIDDLE} fill="url(#middle)" />
      </svg>

      <svg {...layer} style={depth(42)}>
        <defs>
          <linearGradient id="near" gradientUnits="userSpaceOnUse" x1="0" y1="600" x2="0" y2="900">
            <stop offset="0" stopColor="#17403c" />
            <stop offset="1" stopColor="#0a2825" />
          </linearGradient>
        </defs>
        <path d={NEAR} fill="url(#near)" />
      </svg>

      <svg {...layer} style={depth(64)}>
        <rect x="-80" y="838" width="1760" height="400" fill="#051614" />
        {houses.map(({ x, w, h, roof, y, lit }) => (
          <g key={x}>
            <path d={`M${x - 6} ${y - h} L${x + w / 2} ${y - h - roof} L${x + w + 6} ${y - h} Z`} fill="#3f1d1a" />
            <rect x={x} y={y - h} width={w} height={h + 40} fill="#0a2320" />
            {lit && [0.2, 0.6].map((at) => (
              <rect key={at} x={x + w * at} y={y - h + 11} width="9" height="12" rx="1" fill="#fcd34d" />
            ))}
          </g>
        ))}
        {/* the temple */}
        <path d="M352 840 V772 H366 Q372 716 390 690 Q408 716 414 772 H428 V840 Z" fill="#0b2a27" />
        <path d="M390 690 V668 L406 674 L390 680" stroke="#f59e0b" strokeWidth="2" fill="#f59e0b" />
        <rect x="383" y="800" width="14" height="40" rx="7" fill="#fcd34d" />
        {/* the patpedhi */}
        <g>
          <path d="M1140 752 L1250 706 L1360 752 Z" fill="#14413b" />
          <rect x="1150" y="752" width="200" height="90" fill="#0d302c" />
          <circle cx="1250" cy="735" r="9" fill="#fbbf24" />
          {[1172, 1210, 1278, 1316].map((x) => <rect key={x} x={x} y="772" width="14" height="70" rx="2" fill="#1f5a51" />)}
          <rect x="1236" y="790" width="28" height="52" rx="2" fill="#fcd34d" />
          {[1190, 1296].map((x) => <rect key={x} x={x} y="788" width="17" height="22" rx="1" fill="#fcd34d" opacity="0.85" />)}
        </g>
        {[70, 640, 700, 1070, 1430, 1540].map((x, i) => (
          <g key={x} fill="#04211c">
            <rect x={x - 3} y="780" width="6" height="66" />
            <ellipse cx={x} cy={i % 2 ? 768 : 758} rx={i % 2 ? 26 : 32} ry={i % 2 ? 30 : 36} />
          </g>
        ))}
      </svg>
      <div className="absolute inset-0 bg-linear-to-b from-slate-950/45 via-slate-950/35 to-emerald-950/40" />
    </div>
  );
}
