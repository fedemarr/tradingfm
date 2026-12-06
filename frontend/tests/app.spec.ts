import { test, expect, type Page } from "@playwright/test";

async function navigate(page: Page, name: string) {
  if (await page.getByRole("button", { name: "Abrir navegación" }).isVisible())
    await page.getByRole("button", { name: "Abrir navegación" }).click();
  await page
    .getByRole("navigation")
    .getByRole("button", {
      name: name === "Trading" ? "Trading 2" : name,
      exact: true,
    })
    .click();
}
test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Patrimonio invertido conocido")).toBeVisible();
});

test("navegación, temas, separación de espacios y layout", async ({
  page,
}, info) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  for (const name of [
    "Trading",
    "Mis inversiones",
    "Plan mensual",
    "Riesgo",
    "Integraciones",
    "Presupuesto IA",
  ]) {
    await navigate(page, name);
    await expect(
      page.getByRole("heading", { name, exact: true }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
  }
  await page.getByRole("button", { name: "Cambiar tema" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByLabel("Espacio de datos").selectOption("personal");
  await navigate(page, "Mis inversiones");
  await expect(
    page.getByText("Todavía no hay registros.").first(),
  ).toBeVisible();
  await page.getByLabel("Espacio de datos").selectOption("demo");
  await navigate(page, "Inicio");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: `test-results/home-${info.project.name}.png`,
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("registro de instrumento, compra, cotización y cartera", async ({
  page,
}, info) => {
  const ticker = `TEST${Date.now().toString().slice(-8)}`;
  await navigate(page, "Mis inversiones");
  await page.getByRole("button", { name: "Registrar", exact: true }).click();
  const instrument = page.locator("form").filter({
    has: page.getByRole("heading", { name: "Agregar instrumento" }),
  });
  await instrument
    .getByLabel("Nombre", { exact: true })
    .fill(`Prueba ${info.project.name}`);
  await instrument.getByLabel("Ticker", { exact: true }).fill(ticker);
  await instrument.getByRole("button", { name: "Guardar registro" }).click();
  await expect(instrument.getByRole("status")).toHaveText("Registro guardado.");
  const movement = page.locator("form").filter({
    has: page.getByRole("heading", { name: "Registrar movimiento" }),
  });
  await movement.getByLabel("Tipo de movimiento").selectOption("buy");
  const option = await movement
    .getByRole("combobox", { name: "Instrumento", exact: true })
    .locator("option")
    .filter({ hasText: ticker })
    .getAttribute("value");
  await movement
    .getByRole("combobox", { name: "Instrumento", exact: true })
    .selectOption(option!);
  await movement.getByLabel("Cuenta / broker").fill("Broker prueba");
  await movement
    .getByLabel("Cantidad / nominales / multiplicador split")
    .fill("2");
  await movement.getByLabel("Precio según convención").fill("100");
  await movement.getByRole("button", { name: "Guardar registro" }).click();
  await expect(movement.getByRole("status")).toHaveText("Registro guardado.");
  const quote = page
    .locator("form")
    .filter({ has: page.getByRole("heading", { name: "Cotización manual" }) });
  await quote
    .getByRole("combobox", { name: "Instrumento", exact: true })
    .selectOption(option!);
  await quote.getByLabel("Precio o valor total manual").fill("110");
  await quote.getByRole("button", { name: "Guardar registro" }).click();
  await expect(quote.getByRole("status")).toHaveText("Registro guardado.");
  await page.getByRole("button", { name: "Cartera", exact: true }).click();
  await expect(
    page.getByRole("cell", { name: `${ticker} · BYMA · ARS` }),
  ).toBeVisible();
});

test("ejecución simulada, escenario con pérdidas y rechazo de aporte excesivo", async ({
  page,
}) => {
  await navigate(page, "Trading");
  const trade = page.locator("form").filter({
    has: page.getByRole("heading", { name: "Informar una ejecución" }),
  });
  await trade.getByLabel("Cantidad", { exact: true }).fill("0.01");
  await trade.getByLabel("Precio de ejecución").fill("100");
  await trade.getByLabel("Stop de seguimiento").fill("90");
  await trade.getByLabel("Objetivo", { exact: true }).fill("120");
  await trade.getByRole("button", { name: "Registrar ejecución" }).click();
  await expect(trade.getByRole("status")).toHaveText("Registro guardado.");
  await navigate(page, "Plan mensual");
  const plan = page.locator("form").filter({
    has: page.getByRole("heading", {
      name: "Diseñar un escenario de aporte",
    }),
  });
  await plan.getByLabel("Rendimiento anual hipotético").fill("-0.2");
  await plan
    .getByRole("button", { name: "Calcular y guardar escenario" })
    .click();
  await expect(plan.getByRole("status")).toHaveText("Registro guardado.");
  await expect(
    page.getByText("Rendimiento hipotético", { exact: true }),
  ).toBeVisible();
  await plan.getByLabel("Aporte elegido").fill("999999999");
  await plan
    .getByRole("button", { name: "Calcular y guardar escenario" })
    .click();
  await expect(plan.getByRole("alert")).toContainText("Aporte excede");
});
