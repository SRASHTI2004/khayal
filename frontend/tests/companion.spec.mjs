import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

// Each case starts before the first demo reminder, even if the preceding case failed.
test.beforeEach(async ({request}) => {
  expect((await request.post("/api/demo/load")).ok()).toBeTruthy();
});

async function layout(page, mobile) {
  await page.evaluate(() => document.fonts.ready);
  const problems = await page.evaluate(mobile => {
    const issues = [];
    if (document.documentElement.scrollWidth > innerWidth) issues.push("horizontal page overflow");
    for (const el of document.querySelectorAll("body *")) {
      const rect = el.getBoundingClientRect();
      if (!rect.width || !rect.height || el.closest("svg") || !el.checkVisibility()) continue;
      const textNodes = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim());
      const hasText = textNodes.length > 0;
      if (mobile && (hasText || el.matches("input,select")) && parseFloat(getComputedStyle(el).fontSize)<24) {
        issues.push("small text: "+el.textContent.slice(0,45));
      }
      if (el.matches("button,summary,a,input:not([type=file]),select") && (rect.width < 55.99 || rect.height < 55.99)) issues.push("small target: "+el.textContent.trim());
      for (const node of textNodes) {
        const range = document.createRange();
        range.selectNodeContents(node);
        const nav = el.closest(".nav-item")?.getBoundingClientRect();
        const left = nav?.left ?? 0;
        const right = nav?.right ?? innerWidth;
        if ([...range.getClientRects()].some(line => line.left < left - 1 || line.right > right + 1)) {
          issues.push("text outside viewport: " + node.textContent.trim());
        }
      }
    }
    return issues;
  }, mobile);
  expect(problems).toEqual([]);
}
async function demo(page) {
  await page.getByRole("button",{name:/Demo tools/}).click();
  await Promise.all([
    page.waitForResponse(r => r.url().endsWith("/api/demo/load") && r.status() === 200),
    page.getByRole("button",{name:/Try with Demo Data/}).click(),
  ]);
  await expect(page.getByText("Suprabhat, Kamla ji")).toBeVisible();
  await page.getByRole("button",{name:/Demo tools/}).click();
}
for (const width of [320,390,1440]) {
  test("all five screens at "+width+"px", async ({page}, info) => {
    const errors = [], external = [];
    page.on("pageerror", error => errors.push(error.message));
    page.on("request", req => { if (/^https?:/.test(req.url()) && new URL(req.url()).origin !== new URL(info.project.use.baseURL).origin) external.push(req.url()); });
    const mobile = width < 768;
    await page.setViewportSize({width,height:mobile?844:1000});
    await page.goto("/");
    await demo(page);
    await expect(page.getByText("Demo clock on")).toBeVisible();
    await expect(page.locator("header time")).toContainText("07:59");
    const primary = page.getByRole("button", {name:/Tap to speak/});
    await expect(primary).toHaveCSS("background-color", "rgb(194, 65, 12)");
    await expect(primary).toHaveCSS("color", "rgb(255, 255, 255)");
    for (const tab of ["Home","Today","Schedule","Family","Summary"]) {
      const navButton = page.getByRole("navigation").getByRole("button",{name:new RegExp(`[\\u0900-\\u097F].*${tab}`)});
      await navButton.click();
      await expect(navButton).toHaveAttribute("aria-current", "page");
      await layout(page,mobile);
      if(tab==="Family") await expect(page.locator(".message-bubble")).toContainText("Metformin 500 has only 8");
      if(tab==="Summary") {
        await expect(page.locator(".day-strip>div")).toHaveCount(7);
        await expect(page.locator(".summary-stats")).toContainText("5 of 5");
      }
      const result = await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21aa"]).analyze();
      expect(result.violations.map(v => [v.id,v.nodes.map(n => n.target)])).toEqual([]);
      await page.screenshot({path:info.outputPath(tab+".png"),animations:"disabled"});
    }
    expect(errors).toEqual([]);
    expect(external).toEqual([]);
  });
}
test("mobile dose actions, stock updates, contact, strip upload and reminder dialog", async ({page}) => {
  await page.setViewportSize({width:390,height:844});
  await page.goto("/");
  await demo(page);
  const tab = name => page.getByRole("navigation").getByRole("button",{name:new RegExp(name)}).click();
  await tab("Schedule");
  const telma = page.locator(".timeline>.card").filter({has:page.getByRole("heading",{name:"Telma 40"})});
  await telma.getByRole("button",{name:/Test Low/}).click();
  await expect(telma).toContainText("Low stock");
  await telma.getByRole("button",{name:/Strip Photo/}).click();
  const dialog = page.getByRole("dialog");
  await layout(page,true);
  await dialog.locator("input[type=file]").setInputFiles({name:"strip.png",mimeType:"image/png",
    buffer:Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l9sAAAAASUVORK5CYII=","base64")});
  await dialog.getByRole("button",{name:/Save Strip Photo/}).click();
  await expect(telma.locator("img")).toBeVisible();
  await tab("Family");
  await expect(page.locator(".message-bubble")).toHaveCount(2);
  await page.getByRole("textbox",{name:/Contact Name/}).fill("Anita");
  await page.getByRole("button",{name:/Save Contact/}).click();
  await expect(page.getByRole("button",{name:/Saved!/})).toBeVisible();
  await tab("Today");
  const dose = page.getByRole("article").filter({has:page.getByRole("heading",{name:"Telma 40"})});
  await dose.getByRole("button",{name:/Taken/}).click();
  await expect(dose.locator(".badge")).toContainText("Taken");
  await page.getByRole("button",{name:/Demo tools/}).click();
  await page.getByRole("button",{name:/Try with Demo Data/}).click();
  await page.getByRole("button",{name:/Louder/}).click();
  await expect(dialog).toBeVisible();
  await layout(page,true);
  await expect(dialog.getByRole("heading")).toHaveText("Telma 40");
  await dialog.getByRole("button",{name:/Remind Later/}).click();
  await expect(dialog).toHaveCount(0);
  await expect(dose.locator(".badge")).toContainText("Snoozed");
});

test("loading failure offers a working retry", async ({page}) => {
  await page.route("**/api/profile",route => route.fulfill({status:503,body:"unavailable"}));
  await page.goto("/");
  await expect(page.getByRole("alert")).toBeVisible();
  await page.unroute("**/api/profile");
  await page.getByRole("button",{name:/Retry/}).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await expect(page.getByRole("button",{name:/Tap to speak/})).toBeVisible();
});

test("offline demo controls, real India clock and interim voice confirmation", async ({page}) => {
  await page.addInitScript(() => {
    window.SpeechRecognition = class {
      start(){window.testRecognition = this;}
      stop(){this.onend?.();}
    };
  });
  await page.goto("/");
  await demo(page);
  await page.getByRole("button",{name:/Tap to speak/}).click();
  await page.evaluate(() => window.testRecognition.onresult({results:[{isFinal:false,0:{transcript:"Which tablet"}}]}));
  await expect(page.locator(".transcript")).toContainText("Which tablet");
  await page.evaluate(() => window.testRecognition.onresult({results:[{isFinal:true,0:{transcript:"Which tablet is finishing soon?",confidence:.91}}]}));
  await expect(page.locator(".voice-controls")).toContainText("Metformin");
  await expect(page.locator(".transcript")).toContainText("91%");
  await page.getByRole("button",{name:/Demo tools/}).click();
  await page.getByRole("button",{name:/Test Noise/}).click();
  await expect(page.getByRole("button",{name:/Le li \(Taken\)/})).toBeVisible();
  await page.getByRole("button",{name:/Live time/}).click();
  await expect(page.getByText("Demo clock on")).toHaveCount(0);
  const india = await page.evaluate(() => new Date().toLocaleTimeString("en-IN",{timeZone:"Asia/Kolkata",hour:"2-digit",minute:"2-digit"}));
  await expect(page.locator("header time")).toHaveText(india+" IST");
});
