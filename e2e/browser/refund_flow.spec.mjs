import { expect, test } from "@playwright/test";

async function waitForRun(request, runId, status) {
  for (let attempt = 0; attempt < 300; attempt += 1) {
    const run = await (await request.get(`/api/runs/${runId}`)).json();
    expect(run.status, JSON.stringify(run)).not.toBe("failed");
    if (run.status === status) return run;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error(`${runId} never reached ${status}`);
}

async function createOrder(request, orderNumber) {
  const response = await request.post("/api/orders", {
    data: {
      order_number: orderNumber,
      customer_id: 1,
      product_id: 1,
      quantity: 1,
      ordered_at: new Date().toISOString(),
      status: "delivered",
      refund_status: "none",
    },
  });
  expect(response.status()).toBe(201);
  return response.json();
}

async function identifyAsMaya(page) {
  await page.goto("/");
  await page.getByText("Check your orders", { exact: true }).click();
  await page.getByLabel("Name", { exact: true }).fill("Maya Chen");
  await page.getByLabel("Email", { exact: true }).fill("maya@example.test");
  await page.getByRole("button", { name: "Find my orders" }).click();
  await page.getByRole("heading", { name: "My orders", exact: true }).waitFor();
}

async function submitRefund(page, orderNumber, message) {
  await page.getByLabel("What is this about?").selectOption(orderNumber);
  await page.getByLabel("Message", { exact: true }).fill(message);
  const submitted = page.waitForResponse(
    (response) => response.url().endsWith("/api/runs") && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Start support request" }).click();
  return (await submitted).json();
}

async function expectNoSideways(page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
}

test("two conversations about one order: the employee approves one and the other is refused", async ({ page, request }) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const orderNumber = `ORD-B${Date.now()}`;
  await createOrder(request, orderNumber);
  const runs = [];
  await identifyAsMaya(page);
  for (const attempt of [1, 2]) {
    // The identity stays with the browser session, so each new conversation starts at the portal.
    await page.goto("/");
    runs.push(await submitRefund(page, orderNumber, `Refund my damaged order. Conversation ${attempt}.`));
  }
  for (const run of runs) await waitForRun(request, run.run_id, "awaiting_approval");

  await page.goto("/employees/approvals");
  const first = page.locator("article.inbox-item").filter({ hasText: runs[0].run_id });
  await first.getByRole("button", { name: "Approve refund", exact: true }).click();
  await waitForRun(request, runs[0].run_id, "completed");
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoSideways(page);
  await page.setViewportSize({ width: 1280, height: 1000 });
  const second = page.locator("article.inbox-item").filter({ hasText: runs[1].run_id });
  await second.getByRole("button", { name: "Reject refund", exact: true }).click();
  const refused = await waitForRun(request, runs[1].run_id, "completed");
  expect(refused.answer).toMatch(/already.*approved/i);

  await page.goto("/");
  const card = page.locator(".order-card").filter({ hasText: orderNumber });
  await expect(card).toContainText("approved");
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoSideways(page);
  expect(errors).toEqual([]);
});

test("an order whose amount changes during review is not refunded", async ({ page, request }) => {
  const orderNumber = `ORD-C${Date.now()}`;
  const order = await createOrder(request, orderNumber);
  await identifyAsMaya(page);
  const run = await submitRefund(page, orderNumber, "Refund my damaged order.");
  const paused = await waitForRun(request, run.run_id, "awaiting_approval");
  expect(paused.proposed_refund.amount_cents).toBe(2999);

  const update = await request.put(`/api/orders/${order.id}`, {
    data: { ...order, id: undefined, quantity: 2 },
  });
  expect(update.status()).toBe(200);
  await page.goto("/employees/approvals");
  const card = page.locator("article.inbox-item").filter({ hasText: run.run_id });
  await card.getByRole("button", { name: "Approve refund", exact: true }).click();
  const completed = await waitForRun(request, run.run_id, "completed");
  expect(completed.answer).toMatch(/amount changed.*new review/i);

  await page.goto(`/customer/runs/${run.run_id}`);
  await page.getByText("Final answer", { exact: true }).waitFor();
  await expect(page.locator(".answer-card")).toContainText("amount changed");
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoSideways(page);
});
