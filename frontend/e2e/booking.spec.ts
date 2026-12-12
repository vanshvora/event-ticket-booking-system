import { expect, test } from '@playwright/test'
import { readdir, readFile } from 'node:fs/promises'

async function mailedCode(email: string, subject: string) {
  const mailbox = process.env.AFTERHOURS_E2E_MAILBOX
  if (!mailbox) throw new Error('The browser test mailbox is not configured.')
  let code: string | undefined
  await expect.poll(async () => {
    const files = await readdir(mailbox).catch(() => [])
    for (const file of files.sort().reverse()) {
      const mail = await readFile(`${mailbox}/${file}`, 'utf8')
      if (mail.includes(`To: ${email}`) && mail.includes(`Subject: ${subject}`)) {
        code = mail.match(/code is (\d{6})/)?.[1]
        if (code) return true
      }
    }
    return false
  }).toBe(true)
  return code!
}

test('a buyer can find, book and cancel an event created by staff', async ({ page, request }) => {
  const future = new Date(Date.now() + 14 * 86400_000).toISOString().slice(0, 16)
  const code = `LIVE-${Date.now()}`
  await page.goto('/')
  await page.getByRole('link', { name: 'Sign in' }).first().click()
  await page.getByLabel('Email').fill('staff@afterhours.test')
  await page.getByLabel('Password', { exact: true }).fill('StaffE2e!5724')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Manage events' }).click()
  await page.getByRole('button', { name: 'New event' }).click()
  await page.getByLabel('Event code').fill(code)
  await page.getByLabel('Event name').fill('Blue Room Jazz')
  await page.getByLabel('Venue', { exact: true }).fill('Blue Room')
  await page.getByLabel('Category', { exact: true }).fill('Jazz')
  await page.getByLabel('Starts at').fill(future)
  await page.getByLabel('Ticket price').fill('12.50')
  await page.getByLabel('Available seats').fill('2')
  await page.getByRole('button', { name: 'Save event' }).click()
  await expect(page.getByText('Blue Room Jazz', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Add seats', exact: true }).click()
  await page.getByLabel('Seats to add').fill('1')
  await page.getByRole('button', { name: 'Confirm seat increase' }).click()
  await expect(page.getByText('3 seats available', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Edit', exact: true }).click()
  await page.getByLabel('Event name').fill('Blue Room Jazz Live')
  await page.getByRole('button', { name: 'Save event' }).click()
  await expect(page.getByText('Blue Room Jazz Live', { exact: true })).toBeVisible()
  const staffLogin = await request.post('/api/auth/login', {
    data: { email: 'staff@afterhours.test', password: 'StaffE2e!5724' },
  })
  expect(staffLogin.ok()).toBeTruthy()
  const { access } = await staffLogin.json()
  const nearbyEvent = await request.post('/api/events', {
    headers: { Authorization: `Bearer ${access}` },
    data: {
      event_code: `${code}-OTHER`, name: 'Annex Night', venue: 'Blue Room Annex', category: 'Jazz',
      starts_at: `${future}:00+05:30`, ticket_price: '24.00', seats_available: 0,
    },
  })
  expect(nearbyEvent.status()).toBe(201)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/#\/$/)

  await page.getByRole('link', { name: 'Create an account' }).first().click()
  const buyerEmail = `buyer-${code}@afterhours.test`
  await page.getByLabel('Email').fill(buyerEmail)
  await page.getByLabel('Password', { exact: true }).fill('Drums!Buyer9624')
  await page.getByLabel('Confirm password', { exact: true }).fill('Drums!Buyer9624')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Verification code').fill(await mailedCode(buyerEmail, 'Your Afterhours email verification code'))
  await page.getByRole('button', { name: 'Verify email' }).click()
  await expect(page.getByRole('link', { name: 'My bookings' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Manage events' })).toHaveCount(0)
  await page.getByText('More filters', { exact: true }).click()
  await expect(page.getByLabel('Min price')).toHaveAttribute('placeholder', 'e.g. 500')
  await expect(page.getByLabel('Max price')).toHaveAttribute('placeholder', 'e.g. 2000')
  await expect(page.getByRole('heading', { name: 'Annex Night' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Book Annex Night' })).toBeDisabled()
  await page.getByRole('combobox', { name: 'Venue' }).selectOption({ label: 'Blue Room' })
  await page.getByRole('combobox', { name: 'Category' }).selectOption({ label: 'Jazz' })
  await expect(page.getByRole('heading', { name: 'Annex Night' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Blue Room Jazz Live' })).toBeVisible()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  const results = page.waitForResponse((response) => response.url().includes('/api/events/search?name=Blue+Room'))
  await page.getByRole('searchbox', { name: 'Search by name' }).fill('Blue Room')
  expect((await results).status()).toBe(200)
  await page.getByRole('link', { name: 'Book Blue Room Jazz Live' }).click()
  await page.getByLabel('Ticket quantity').fill('2')
  await page.getByRole('button', { name: 'Confirm booking' }).click()
  await expect(page.getByRole('heading', { name: 'Booking confirmed' })).toBeVisible()
  await page.reload()
  await page.getByRole('link', { name: 'My bookings' }).click()
  await expect(page.getByText('Blue Room Jazz Live', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Cancel booking' }).click()
  await page.getByRole('button', { name: 'Confirm cancellation' }).click()
  await expect(page.getByText('Cancelled', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Cancel booking' })).toHaveCount(0)
})

test('forgot password emails a code and lets staff sign in again without an OTP', async ({ page }) => {
  const email = 'reset-staff@afterhours.test'
  const password = 'StaffChanged!842r'
  await page.goto('/#/login')
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill('wrong-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText('Email or password is incorrect.')
  await page.getByRole('link', { name: 'Forgot password?' }).click()
  await page.getByLabel('Email').fill(email)
  await page.getByRole('button', { name: 'Send reset code' }).click()
  await page.getByLabel('Reset code').fill(await mailedCode(email, 'Your Afterhours password reset code'))
  await expect(page.getByLabel('New password', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Verify code' }).click()
  await page.getByLabel('New password', { exact: true }).fill(password)
  await page.getByLabel('Confirm new password').fill(password)
  await page.getByRole('button', { name: 'Save new password' }).click()
  await expect(page.getByRole('heading', { name: 'Password updated' })).toBeVisible()
  await page.locator('main').getByRole('link', { name: 'Sign in' }).click()
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('link', { name: 'Manage events' })).toBeVisible()
})

test('staff can delete an unbooked event from the management page', async ({ page, request }) => {
  const response = await request.post('/api/auth/login', {
    data: { email: 'staff@afterhours.test', password: 'StaffE2e!5724' },
  })
  expect(response.ok()).toBeTruthy()
  const { access } = await response.json()
  const created = await request.post('/api/events', {
    headers: { Authorization: `Bearer ${access}` },
    data: {
      event_code: 'DELETE-UI', name: 'Delete browser event', venue: 'Main Hall', category: 'Live',
      starts_at: new Date(Date.now() + 86400_000).toISOString(), ticket_price: '15.00', seats_available: 5,
    },
  })
  expect(created.status()).toBe(201)
  await page.goto('/#/manage')
  await page.getByLabel('Email').fill('staff@afterhours.test')
  await page.getByLabel('Password', { exact: true }).fill('StaffE2e!5724')
  await page.getByRole('button', { name: 'Sign in' }).click()
  const row = page.getByRole('listitem').filter({ hasText: 'Delete browser event' })
  await row.getByRole('button', { name: 'Delete', exact: true }).click()
  await page.getByRole('button', { name: 'Confirm deletion' }).click()
  await expect(page.getByText('Event deleted.')).toBeVisible()
  await expect(row).toHaveCount(0)
})

test('guest navigation fits a small mobile viewport and protects account routes', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await page.goto('/#/bookings')
  await expect(page.getByRole('heading', { name: 'Sign in', exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'Afterhours home' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
})

test('landing page loads the responsive hero without blocking on an API request', async ({ browser }) => {
  for (const width of [1440, 375]) {
    const context = await browser.newContext({
      baseURL: 'http://127.0.0.1:5173',
      viewport: { width, height: 900 },
    })
    const page = await context.newPage()
    const apiRequests: string[] = []
    page.on('request', (request) => {
      if (request.url().includes('/api/')) apiRequests.push(request.url())
    })
    try {
      await page.goto('/')
      const assets = await page.locator('.hero img').evaluate(async (image: HTMLImageElement) => {
        await image.decode()
        const hero = performance.getEntriesByName(image.currentSrc)[0] as PerformanceResourceTiming
        const navigation = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming
        return { heroBytes: hero.encodedBodySize, pageLoadMs: Math.round(navigation.loadEventEnd), source: image.currentSrc }
      })
      expect(assets.source).toContain(width === 375 ? 'afterhours-small.webp' : 'afterhours.webp')
      expect(apiRequests).toHaveLength(0)
      expect(assets.heroBytes).toBeGreaterThan(0)
      expect(assets.heroBytes).toBeLessThan(width === 375 ? 40_000 : 80_000)
      console.log(`Landing page ${width}px: ${assets.heroBytes} B hero, ${assets.pageLoadMs} ms load event`)
    } finally {
      await context.close()
    }
  }
})
