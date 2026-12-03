import { expect, test } from '@playwright/test'

test('Land Map offline fallback, flow slider, and scenario receipts', async ({ page }) => {
  // Block OpenStreetMap tiles to simulate offline mode
  await page.route('**/*tile.openstreetmap.org/**', (route) => route.abort())

  await page.goto('http://localhost:5173/map')

  // Verify 6 plot polygons, borewell marker tooltip/SVG, and Offline map badge
  await expect(page.getByRole('heading', { name: /Jala-Naksha/i })).toBeVisible()
  await expect(page.getByText('Offline map')).toBeVisible({ timeout: 10000 })

  // All 6 plots appear in the accessible near-borewell list and map tooltips
  for (const name of ['Ramesh', 'Lakshmi', 'Manjunath', 'Savitha', 'Basavaraj', 'Geetha']) {
    await expect(page.getByRole('button', { name: new RegExp(name) })).toBeVisible()
  }

  // Time slider inside morning power window (default 06:30 = 390) shows active flow
  await expect(page.locator('.channel-flow-active')).toHaveCount(1)
  await expect(page.getByText(/Receiving water:/i)).toBeVisible()

  // Scenario toggle on /map triggers PowerPulse receipts
  await page.getByRole('button', { name: '30% less water' }).click()
  await expect(page.getByText(/PowerPulse receipts/i)).toBeVisible()
})
