import { expect, test } from '@playwright/test'

test('Login page, unmapped farmer onboarding, and multi-tab WebSocket live sync', async ({
  browser,
}) => {
  const ctxA = await browser.newContext()
  const ctxB = await browser.newContext()
  const pageA = await ctxA.newPage()
  const pageB = await ctxB.newPage()

  try {
    // Ensure clean seeded state
    await pageA.request.post('http://localhost:5173/api/reset')

    // Tab A: Direct dashboard access works without login wall
    await pageA.goto('http://localhost:5173/')
    await expect(pageA.getByText('NeerNeeti').first()).toBeVisible()
    await expect(pageA.getByText('Live', { exact: true })).toBeVisible({ timeout: 10000 })

    // Tab B: Open /login, verify branding & 1-tap farmer entry
    await pageB.goto('http://localhost:5173/login')
    await expect(pageB.getByText('Village Borewell Access')).toBeVisible()
    await pageB.getByRole('button', { name: 'Individual Farmer' }).click()
    await pageB.getByRole('button', { name: '1-Tap Farmer Entry' }).click()
    await expect(pageB.getByRole('heading', { name: 'Farmer View' })).toBeVisible({ timeout: 10000 })

    // Tab A: Add a 7th farmer WITHOUT polygon
    await pageA.getByRole('button', { name: '+ Add Farmer' }).click()
    await pageA.getByPlaceholder('e.g. Ramesh').fill('Kiran')
    await pageA.getByRole('button', { name: 'Add farmer & replan' }).click()

    // Tab B receives live WebSocket update without reload and shows Kiran in selector
    await expect(pageB.locator('select option', { hasText: 'Kiran' })).toBeAttached({
      timeout: 10000,
    })

    // Tab B casts live Sabha vote; Tab A opens Sabha Mode and sees 1/4 agree
    await pageB.getByRole('button', { name: /Agree to plan/i }).click()
    await expect(pageB.getByText(/Sabha: 1\/4/i)).toBeVisible({ timeout: 10000 })

    await pageA.getByRole('button', { name: 'Open Sabha mode' }).click()
    await expect(pageA.getByText('Waiting for quorum (1/4)')).toBeVisible({ timeout: 10000 })
  } finally {
    await pageA.request.post('http://localhost:5173/api/reset').catch(() => {})
    await ctxA.close()
    await ctxB.close()
  }
})
