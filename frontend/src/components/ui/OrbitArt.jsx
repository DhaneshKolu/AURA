import { memo } from "react";
// A twisted ring traced by a family of tilted ellipses.
export default memo(function OrbitArt() {
  return (
    <svg className="orbitArt" viewBox="-205 -170 410 340" aria-hidden="true">
      <defs>
        <linearGradient id="silk" x1="0" x2="1" y1="0" y2="1">
          <stop stopColor="#64e7ff" />
          <stop offset=".38" stopColor="#6472ff" />
          <stop offset=".72" stopColor="#c193ff" />
          <stop offset="1" stopColor="#ff9acf" />
        </linearGradient>
      </defs>
      <g className="ribbon">
        {Array.from({ length: 130 }, (_, i) => {
          const a = (i * Math.PI) / 65;
          return (
            <ellipse
              key={i}
              cx="105"
              rx={54 + 16 * Math.sin(3 * a)}
              ry="69"
              stroke="url(#silk)"
              strokeWidth=".94"
              opacity=".8"
              fill="none"
              transform={
                "rotate(" +
                (i * 360) / 130 +
                ") translate(0 " +
                18 * Math.sin(2 * a) +
                ") rotate(" +
                (i * 180) / 130 +
                " 105 0)"
              }
            />
          );
        })}
      </g>
    </svg>
  );
});
