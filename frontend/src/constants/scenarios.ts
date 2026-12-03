/**
 * Shared PowerPulse demo scenario parameters used by the Dashboard hero controls.
 *
 * Minutes are minutes since midnight (08:05 = 485, 08:30 = 510).
 * Keeping them in one constants module avoids scattered magic numbers in components.
 */
export const DEMO_SCENARIOS = {
  shortage: {
    pct: 0.3,
    atTimeMin: 485, // 08:05
  },
  powerCut: {
    atTimeMin: 485, // 08:05
    cutStartMin: 485, // 08:05
    cutEndMin: 510, // 08:30
  },
} as const
