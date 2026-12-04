import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

test("full DevPilot X end-to-end intelligence workflow", async ({ page }) => {
  const uniqueEmail = `e2e-${Date.now()}@example.com`;
  const sampleRepoPath = fileURLToPath(new URL("../../samples/ecommerce-platform", import.meta.url));

  // 1. Register new user & verify Overview Dashboard empty/initial state
  await page.goto("/register");
  await page.getByLabel("Full name").fill("E2E Reviewer");
  await page.getByLabel(/Workspace/i).fill("E2E Workspace");
  await page.getByLabel("Email address").fill(uniqueEmail);
  await page.getByLabel(/Password/i).fill("StrongPass123!");
  await page.getByRole("button", { name: /Create account/i }).click();

  await expect(page.getByRole("heading", { name: "Platform Overview" })).toBeVisible();
  await expect(page.getByText("No analysis runs recorded yet")).toBeVisible();

  // 2. Create project & connect 6-service sample e-commerce repository
  await page.getByRole("link", { name: "Projects", exact: true }).click();
  await page.getByRole("button", { name: /Create Project/i }).click();
  await page.getByLabel("Project Name").fill("E-Commerce Checkout E2E");
  await page.getByLabel("Criticality").selectOption("critical");
  await page.getByRole("button", { name: /^Create Project$/i }).click();

  await page.getByText("E-Commerce Checkout E2E").first().click();
  await expect(page.getByRole("heading", { name: "E-Commerce Checkout E2E" })).toBeVisible();

  await page.getByLabel("Repository Name").fill("ecommerce-platform");
  await page.getByLabel("Provider").selectOption("local");
  await page.getByLabel("Local Directory Path").fill(sampleRepoPath);
  await page.getByRole("button", { name: /Connect Repository/i }).click();

  await expect(page.getByText("ecommerce-platform").first()).toBeVisible();
  await page.getByRole("button", { name: /Run Ingestion/i }).click();
  await expect(page.getByText(/Ingestion complete:/i)).toBeVisible({ timeout: 20_000 });

  // 3. Repository Explorer
  await page.getByRole("link", { name: "Repository Explorer", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Repository Explorer" })).toBeVisible();
  await expect(page.getByText("process_payment").first()).toBeVisible();

  // 4. Architecture Map (React Flow)
  await page.getByRole("link", { name: "Architecture Map", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Architecture Map" })).toBeVisible();
  await expect(page.getByText(/Showing \d+ nodes/i)).toBeVisible();

  // 5. ImpactTwin Journey Definition
  await page.getByRole("link", { name: "ImpactTwin", exact: true }).click();
  await page.getByRole("button", { name: /Define Journey/i }).click();
  await page.getByRole("button", { name: /Save & Map Journey/i }).click();
  await expect(page.getByRole("heading", { name: "Customer Checkout" })).toBeVisible();

  // 6. Change Impact Analysis
  await page.getByRole("link", { name: "Change Impact", exact: true }).click();
  await page.getByRole("button", { name: /Run Change Impact Analysis/i }).click();
  await expect(page.getByText("Explainable Risk Score")).toBeVisible();

  // 7. API Contracts, Failure Simulator, Reports & Settings
  await page.getByRole("link", { name: "API Contracts", exact: true }).click();
  await page.getByRole("button", { name: /Compare OpenAPI Specs/i }).click();
  await expect(page.getByText(/Detected Breaking Changes/i)).toBeVisible();

  await page.getByRole("link", { name: "Failure Simulator", exact: true }).click();
  await page.getByRole("button", { name: /Plan Simulation/i }).click();
  await expect(page.getByText("Static Predictions & Assumptions")).toBeVisible();

  await page.getByRole("link", { name: "Reports", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Analysis Reports" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Markdown/i })).toBeVisible();

  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(page.getByText(uniqueEmail)).toBeVisible();
});
