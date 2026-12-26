import { expect, test } from "@playwright/test";
import { serveForecasts } from "./fixture";

test("choosing a period updates the headline, ranges and address", async ({ page }) => {
  await serveForecasts(page);
  await page.goto("/?symbol=ABC");
  await expect(page.getByText("yearly volatility expected over the next 5 trading days")).toBeVisible();
  const longest = page.getByRole("button", { name: /Next 21 trading days/ });
  await longest.click();
  await expect(longest).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("yearly volatility expected over the next 21 trading days")).toBeVisible();
  await expect(page).toHaveURL(/days=21/);
  const [text, fill] = await longest.evaluate((el) => {
    const style = getComputedStyle(el);
    return [style.color, style.backgroundColor];
  });
  expect(text).toBe("rgb(255, 255, 255)");
  expect(fill).toBe("rgb(14, 90, 138)");
});

test("search finds a company and loads it by keyboard", async ({ page }) => {
  await serveForecasts(page);
  await page.route("**/api/v1/search*", (route) =>
    route.fulfill({
      json: { results: [{ symbol: "INFY.NS", name: "Infosys", kind: "Stock", exchange: "NSE" }] },
    }),
  );
  await page.goto("/");
  await page.getByRole("combobox").fill("infosys");
  await expect(page.getByRole("option", { name: /INFY.NS/ })).toBeVisible();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "INFY.NS Company" })).toBeVisible();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "AAPL Company" })).toBeVisible();
});

test("holding value follows the range and rejects bad amounts", async ({ page }) => {
  await serveForecasts(page);
  await page.goto("/?symbol=ABC&days=1");
  const input = page.getByLabel("Holding worth");
  await input.fill("50,000");
  await expect(page.getByText("\u2212$1,000 to +$1,000")).toBeVisible();
  await input.fill("10,00,000");
  await expect(page.getByText("\u2212$40,000 to +$40,000")).toBeVisible();
  await input.fill("1,5");
  await expect(page.getByText("Enter an amount above zero")).toBeVisible();
});

test("a range that fell short in testing says so", async ({ page }) => {
  await serveForecasts(page);
  await page.goto("/?symbol=ABC");
  await expect(page.getByText(/Held 88% of the time in 800 past tests. That is less/)).toBeVisible();
  await expect(page.getByText("Held 80% of the time in 800 past tests.")).toBeVisible();
});

test("London prices are shown in pence and holdings in pounds", async ({ page }) => {
  await serveForecasts(page, { currency: "GBp" });
  await page.goto("/?symbol=VOD.L");
  await expect(page.getByText("100.00p", { exact: true })).toBeVisible();
  await expect(page.getByText("GBP", { exact: true })).toBeVisible();
});

test("an error replaces the old forecast and can be retried", async ({ page }) => {
  await page.route("**/api/v1/forecast/*", (route) =>
    route.fulfill({ status: 404, json: { code: "symbol_not_found", message: "No history for NOPE." } }),
  );
  await page.goto("/?symbol=NOPE");
  await expect(page.getByText("No history for NOPE.")).toBeVisible();
  await serveForecasts(page);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByRole("heading", { name: "NOPE Company" })).toBeVisible();
});

test("fits a phone without sideways scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 780 });
  await serveForecasts(page);
  await page.goto("/?symbol=ABC");
  await expect(page.getByText("Which models earned their place")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
});

test("pressing Enter on a name before results arrive still finds the company", async ({ page }) => {
  await serveForecasts(page);
  await page.route("**/api/v1/search*", async (route) => {
    await new Promise((done) => setTimeout(done, 600));
    await route.fulfill({
      json: { results: [{ symbol: "TSLA", name: "Tesla", kind: "Stock", exchange: "NASDAQ" }] },
    });
  });
  await page.goto("/");
  await page.getByRole("combobox").fill("tesla");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "TSLA Company" })).toBeVisible();
});

test("charts can be read with the keyboard", async ({ page }) => {
  await serveForecasts(page);
  await page.goto("/?symbol=ABC");
  const reader = page.getByRole("slider", { name: "Read past forecasts" });
  await reader.focus();
  await page.keyboard.press("ArrowLeft");
  await expect(reader).toHaveAttribute("aria-valuetext", /forecast 20.0%, actual 18.0%/);
  await expect(page.getByText(/Forecast made/).first()).toBeVisible();
});
