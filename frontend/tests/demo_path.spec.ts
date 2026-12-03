import { expect, test } from '@playwright/test'

test('NeerNeeti full demo path smoke test', async ({ page }) => {
  await page.goto('http://localhost:5173/')

  // 1. Dashboard loads
  await expect(page.getByRole('heading', { name: /Six farmers/i })).toBeVisible()
  await expect(page.getByRole('button', { name: /Ramesh/i })).toBeVisible()

  // 2. Field Update -> Touch the soil
  await page.getByRole('button', { name: 'Field Update' }).click()
  await page.getByRole('button', { name: /Crumbles/i }).click()
  await page.getByRole('button', { name: /Save & refresh plan/i }).click()
  await expect(page.getByText(/Updated! Plan refreshed/i)).toBeVisible()
  await page.getByRole('button', { name: /View updated plan/i }).click()

  // 3. Open WhyThisTurn + trigger 30% shortage
  await page.getByRole('button', { name: /Savitha/i }).click()
  await expect(page.getByText(/Why this turn\./i)).toBeVisible()
  await page.getByRole('button', { name: /30% less water/i }).click()
  await expect(page.getByText(/PowerPulse receipts/i)).toBeVisible()

  // 4. Fairness Ledger
  await page.getByRole('button', { name: 'Fairness Ledger' }).click()
  await expect(page.getByRole('heading', { name: /FairShare Ledger/i })).toBeVisible()
  await expect(page.getByText(/Simulation, not a field result/i)).toBeVisible()

  // 5. Sabha Mode -> 4 agrees -> Confirm
  await page.getByRole('button', { name: 'Open Sabha mode' }).click()
  for (const name of ['Ramesh', 'Lakshmi', 'Geetha', 'Savitha']) {
    await page.getByRole('button', { name: new RegExp(name) }).click()
  }
  await page.getByRole('button', { name: /Confirm plan/i }).click()
  await expect(page.getByText(/Deliver step/i)).toBeVisible()

  // 6. Farmer View & Share Card
  await page.getByRole('button', { name: 'Farmer View' }).click()
  await expect(page.getByText(/Confirmed by Sabha/i)).toBeVisible()

  await page.getByRole('button', { name: 'Share Card' }).click()
  await expect(page.getByRole('button', { name: /Download PNG/i })).toBeVisible()

  // 7. Reset demo data
  await page.getByRole('button', { name: 'About & Limits' }).click()
  await page.getByRole('button', { name: /Reset demo data/i }).click()
  await expect(page.getByText(/Demo data restored/i)).toBeVisible()
})
