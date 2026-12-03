import type { PlotPlan } from '../api/client'
import { useI18n } from '../i18n'
import { TIER_COLORS, formatLitres } from '../utils/format'

interface WaterClockProps {
  windows: [number, number][]
  plots: PlotPlan[]
  totalLitres: number
  pumpHours: number
  selectedPlotId: string
  onSelectPlot: (id: string) => void
}

const angleForMin = (m: number) => (m / 1440) * 2 * Math.PI - Math.PI / 2

function pt(r: number, m: number): [number, number] {
  const a = angleForMin(m)
  return [250 + r * Math.cos(a), 250 + r * Math.sin(a)]
}

function sectorPath(r1: number, r2: number, m1: number, m2: number): string {
  const [ax, ay] = pt(r2, m1)
  const [bx, by] = pt(r2, m2)
  const [cx, cy] = pt(r1, m2)
  const [dx, dy] = pt(r1, m1)
  const large = (m2 - m1) / 1440 > 0.5 ? 1 : 0
  return `M${ax.toFixed(1)} ${ay.toFixed(1)} A${r2} ${r2} 0 ${large} 1 ${bx.toFixed(1)} ${by.toFixed(1)} L${cx.toFixed(1)} ${cy.toFixed(1)} A${r1} ${r1} 0 ${large} 0 ${dx.toFixed(1)} ${dy.toFixed(1)} Z`
}

function arcPath(r: number, m1: number, m2: number): string {
  const [ax, ay] = pt(r, m1)
  const [bx, by] = pt(r, m2)
  const large = (m2 - m1) / 1440 > 0.5 ? 1 : 0
  return `M${ax.toFixed(1)} ${ay.toFixed(1)} A${r} ${r} 0 ${large} 1 ${bx.toFixed(1)} ${by.toFixed(1)}`
}

const HOUR_MARKS = [0, 3, 6, 9, 12, 15, 18, 21]

export function WaterClock({
  windows,
  plots,
  totalLitres,
  pumpHours,
  selectedPlotId,
  onSelectPlot,
}: WaterClockProps) {
  const { t } = useI18n()

  const sectors: {
    key: string
    plotId: string
    d: string
    fill: string
    fg: string
    midMin: number
    spanMin: number
  }[] = []

  plots.forEach((p) => {
    const col = TIER_COLORS[p.tier]
    p.slots.forEach(([s, e], idx) => {
      if (e > s) {
        sectors.push({
          key: `${p.id}-${idx}`,
          plotId: p.id,
          d: sectorPath(120, 196, s, e),
          fill: col.fill,
          fg: col.fg,
          midMin: (s + e) / 2,
          spanMin: e - s,
        })
      }
    })
  })

  return (
    <div className="flex flex-col items-center rounded-card bg-cardbg p-6">
      <svg
        viewBox="0 0 500 500"
        className="h-auto w-full max-w-[460px]"
        role="img"
        aria-label={t.clock.ariaLabel}
      >
        <circle cx="250" cy="250" r="226" fill="#FFFFFF" stroke="#DDE3DA" strokeWidth="1.5" />
        <circle cx="250" cy="250" r="112" fill="#F6F8F4" stroke="#DDE3DA" strokeWidth="1.5" />

        {windows.map(([ws, we], i) => (
          <path
            key={`win-${i}`}
            d={arcPath(212, ws, we)}
            fill="none"
            stroke="#0B6E79"
            strokeWidth="12"
            strokeLinecap="round"
          />
        ))}

        {sectors.map((sec) => {
          const isSelected = sec.plotId === selectedPlotId
          const [lx, ly] = pt(158, sec.midMin)
          return (
            <g
              key={sec.key}
              onClick={() => onSelectPlot(sec.plotId)}
              className="cursor-pointer"
            >
              <path
                d={sec.d}
                fill={sec.fill}
                stroke={isSelected ? '#0F1A14' : '#FFFFFF'}
                strokeWidth={isSelected ? 3 : 2}
              />
              {sec.spanMin >= 15 && (
                <text
                  x={lx.toFixed(1)}
                  y={ly.toFixed(1)}
                  textAnchor="middle"
                  dominantBaseline="central"
                  fontFamily="Bricolage Grotesque, sans-serif"
                  fontWeight="700"
                  fontSize={sec.spanMin < 25 ? '14' : '19'}
                  fill={sec.fg}
                  pointerEvents="none"
                >
                  {sec.plotId}
                </text>
              )}
            </g>
          )
        })}

        {HOUR_MARKS.map((h) => {
          const [hx, hy] = pt(240, h * 60)
          return (
            <text
              key={h}
              x={hx.toFixed(1)}
              y={hy.toFixed(1)}
              textAnchor="middle"
              dominantBaseline="central"
              fontFamily="Inter, sans-serif"
              fontSize="12"
              fontWeight="600"
              fill="#4B5A52"
            >
              {String(h).padStart(2, '0')}
            </text>
          )
        })}

        <text
          x="250"
          y="216"
          textAnchor="middle"
          fontFamily="Inter, Noto Sans Kannada, sans-serif"
          fontSize="12"
          fill="#4B5A52"
        >
          {t.clock.waterToShare}
        </text>
        <text
          x="250"
          y="252"
          textAnchor="middle"
          fontFamily="Bricolage Grotesque, sans-serif"
          fontSize="34"
          fontWeight="700"
          fill="#0F1A14"
        >
          {formatLitres(totalLitres)}
        </text>
        <text
          x="250"
          y="278"
          textAnchor="middle"
          fontFamily="Inter, Noto Sans Kannada, sans-serif"
          fontSize="12"
          fill="#4B5A52"
        >
          {t.clock.litres} · {pumpHours} h
        </text>
      </svg>

      <div className="mt-3 flex flex-wrap justify-center gap-x-5 gap-y-2 text-xs font-medium text-muted">
        {(['Critical', 'High', 'Medium', 'Low'] as const).map((tier) => (
          <span key={tier} className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-3 w-3 rounded-sm"
              style={{ backgroundColor: TIER_COLORS[tier].fill }}
              aria-hidden="true"
            />
            {t.tiers[tier]}
          </span>
        ))}
      </div>
    </div>
  )
}
