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
  await expect(page.locator(".home-greeting h1").filter({hasText:"Namaste, Kamla ji"})).toBeVisible();
  await page.getByRole("button",{name:/Demo tools/}).click();
}
for (const width of [320,390,768,1440]) {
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
    await expect(primary).toHaveCSS("background-color", "rgb(244, 231, 203)");
    await expect(primary).toHaveCSS("color", "rgb(22, 62, 50)");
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
      if (process.env.KHAYAL_CAPTURE_SCREENSHOTS === "1" && [390,1440].includes(width)) await page.screenshot({path:info.outputPath(tab+".png"),animations:"disabled",fullPage:true});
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
      start(){window.testRecognition = this; this.onstart?.();}
      stop(){this.onend?.();}
    };
  });
  await page.goto("/");
  await demo(page);
  await page.getByRole("button",{name:/Tap to speak/}).click();
  await expect(page.locator(".hero")).toHaveAttribute("data-voice-state", "listening");
  await page.evaluate(() => window.testRecognition.onresult({results:[{isFinal:false,0:{transcript:"Which tablet"}}]}));
  await expect(page.locator(".transcript")).toContainText("Which tablet");
  await page.evaluate(() => window.testRecognition.onresult({results:[{isFinal:true,0:{transcript:"Which tablet is finishing soon?",confidence:.91}}]}));
  await expect(page.locator(".voice-controls")).toContainText("Metformin");
  await expect(page.locator(".transcript")).toContainText("91%");
  await page.getByRole("button",{name:/Demo tools/}).click();
  await page.getByRole("button",{name:/Test Noise/}).click();
  await expect(page.locator(".hero")).toHaveAttribute("data-voice-state", "error");
  await expect(page.locator(".voice-controls")).toContainText("आपकी बात स्पष्ट नहीं हुई");
  const input = page.getByRole("textbox",{name:/Text command/});
  await input.fill("Dolo 650, one tablet raat 9 baje, khane ke baad, roz");
  await input.press("Enter");
  await expect(page.getByRole("heading",{name:/Confirm New Medicine/})).toBeVisible();
  await page.getByRole("button",{name:/Louder/}).click();
  await page.getByRole("dialog").getByRole("button",{name:/Voice Reply/}).click();
  const [reply] = await Promise.all([
    page.waitForResponse(response => response.url().endsWith("/api/voice/process") && response.ok()),
    page.evaluate(() => window.testRecognition.onresult({results:[{isFinal:true,0:{transcript:"Haan",confidence:.91}}]})),
  ]);
  expect((await reply.json()).intent).toBe("unknown");
  await expect(page.locator(".transcript")).toContainText("Haan");
  await expect(page.getByRole("heading",{name:/Confirm New Medicine/})).toBeVisible();
  expect((await (await page.request.get("/api/medicines")).json()).map(m => m.name)).not.toContain("Dolo");
  await page.getByRole("button",{name:/Live time/}).click();
  await expect(page.getByText("Demo clock on")).toHaveCount(0);
  const india = await page.evaluate(() => new Date().toLocaleTimeString("en-IN",{timeZone:"Asia/Kolkata",hour:"2-digit",minute:"2-digit"}));
  await expect(page.locator("header time")).toHaveText(india+" IST");
});

test("microphone denial keeps typed setup available", async ({page}) => {
  await page.addInitScript(() => {
    window.SpeechRecognition = class {
      start(){queueMicrotask(() => this.onerror?.({error:"not-allowed"}));}
      stop(){}
    };
  });
  await page.goto("/");
  await page.getByRole("button",{name:/Tap to speak/}).click();
  await expect(page.locator(".hero")).toHaveAttribute("data-voice-state","error");
  await expect(page.getByText(/Allow microphone access/)).toBeVisible();
  const input = page.getByRole("textbox",{name:/Text command/});
  await input.fill("Dolo 650, one tablet raat 9 baje, khane ke baad, roz");
  await input.press("Enter");
  await expect(page.getByRole("heading",{name:/Confirm New Medicine/})).toBeVisible();
  await page.getByRole("button",{name:/Yes, Save/}).click();
  await expect(page.getByText(/दवा दर्ज हो गई। Dolo|Saved. Dolo/)).toBeVisible();
});

// Browser events are simulated here. No physical microphone or audible output is tested.
async function installSpeechDouble(page, holdSpeech = false) {
  await page.addInitScript(hold => {
    const events = [];
    window.voiceTest = { events, currentSpeech: null };
    class Recognizer {
      start() {
        events.push("listen:" + this.lang);
        window.voiceTest.recognition = this;
        this.onstart?.();
      }
      abort() { this.onend?.(); }
    }
    window.SpeechRecognition = Recognizer;
    const synthesis = new EventTarget();
    synthesis.getVoices = () => [{ lang:"hi-IN", localService:true }, { lang:"en-IN", localService:true }];
    synthesis.speak = speech => {
      if (window.voiceTest.currentSpeech) events.push("overlap");
      events.push("speak:" + speech.lang + ":" + speech.text);
      window.voiceTest.currentSpeech = speech;
      speech.onstart?.();
      if (!hold) setTimeout(() => {
        if (window.voiceTest.currentSpeech !== speech) return;
        window.voiceTest.currentSpeech = null;
        speech.onend?.();
      }, 40);
    };
    synthesis.cancel = () => {
      events.push("cancel");
      const speech = window.voiceTest.currentSpeech;
      window.voiceTest.currentSpeech = null;
      speech?.onend?.();
    };
    Object.defineProperty(window, "speechSynthesis", { value:synthesis });
    window.AudioContext = undefined;
    window.webkitAudioContext = undefined;
    window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
  }, holdSpeech);
}

test("language persists and reminder audio cancels before an exact Hindi voice reply", async ({page}) => {
  await installSpeechDouble(page, true);
  await page.goto("/");
  const language = page.getByRole("combobox", {name:/Voice language/});
  const mic = page.getByRole("button", {name:/Tap to speak/});
  await expect(language).toHaveValue("hi");
  await language.selectOption("en");
  await expect(language).toHaveValue("en");
  await page.reload();
  await expect(language).toHaveValue("en");
  await mic.click();
  await expect.poll(() => page.evaluate(() => window.voiceTest.events.at(-1))).toBe("listen:en-IN");
  await page.getByRole("button",{name:/Stop listening/}).click();
  await language.selectOption("hinglish");
  await expect(page.getByText(/browser’s Hindi microphone/)).toBeVisible();
  await mic.click();
  await expect.poll(() => page.evaluate(() => window.voiceTest.events.at(-1))).toBe("listen:hi-IN");
  await page.getByRole("button",{name:/Stop listening/}).click();
  await language.selectOption("hi");
  await expect(language).toHaveValue("hi");

  await page.getByRole("button",{name:/Demo tools/}).click();
  await page.getByRole("button",{name:/Run 1-min alert cycle/}).click();
  const callbackEvents = () => page.evaluate(() => window.voiceTest.events);
  await expect.poll(async () => (await callbackEvents()).some(e => /^speak:hi-IN:Telma/.test(e))).toBe(true);
  await page.getByRole("dialog").getByRole("button",{name:/Voice Reply/}).click();
  const log = await callbackEvents();
  expect(log.slice(-2)).toEqual(["cancel", "listen:hi-IN"]);
  await page.waitForTimeout(7200);
  await expect(page.locator("header time")).toContainText("08:00");
  const events = () => page.request.get("/api/today").then(r => r.json());
  const telma = (await events()).events.find(d => d.medicine_name === "Telma");
  await page.evaluate(() => {
    const recognition = window.voiceTest.recognition;
    const result = {results:[{isFinal:true, 0:{transcript:"मैंने अपनी दवाई ले ली है।", confidence:1}}]};
    recognition.onresult(result);
    recognition.onresult(result);
  });
  await expect.poll(async () => (await events()).events.find(d => d.id === telma.id).status).toBe("taken");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await callbackEvents()).filter(e => e === "overlap" || /^(?:speak):hi-IN:Telma .* तय समय/.test(e))).toHaveLength(1);
  const stock = (await (await page.request.get("/api/medicines")).json()).find(m => m.name === "Telma");
  expect(stock.stock_count).toBe(11);
  const alerts = await (await page.request.get("/api/family/outbox")).json();
  expect(alerts.some(item => item.alert_type === "missed_dose" && item.medicine_name === "Telma")).toBe(false);
});

test("accelerated demo reports only the missed-dose draft that was created", async ({page}) => {
  await installSpeechDouble(page);
  await page.goto("/");
  await page.getByRole("button",{name:/Demo tools/}).click();
  await page.getByRole("button",{name:/Run 1-min alert cycle/}).click();
  await expect(page.getByRole("heading",{name:"Family circle"})).toBeVisible({timeout:65000});
  await expect(page.getByText(/WhatsApp draft is ready to review/)).toBeVisible();
  const alerts = await (await page.request.get("/api/family/outbox")).json();
  expect(alerts.filter(item => item.alert_type === "missed_dose" && item.medicine_name === "Telma")).toHaveLength(1);
  const log = await page.evaluate(() => window.voiceTest.events);
  expect(log).not.toContain("overlap");
  expect(log.filter(x => x.startsWith("speak:hi-IN:Telma"))).toHaveLength(5);
  await page.waitForTimeout(4500); // Include a normal polling tick after demo completion.
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const today = await (await page.request.get("/api/today")).json();
  expect((await page.request.post("/api/demo/clock", {data:{set_iso:today.effective_now.slice(0,10) + "T20:30:00"}})).ok()).toBeTruthy();
  await expect(page.getByRole("dialog").getByRole("heading")).toHaveText("Metformin 500", {timeout:7500});
});


test("owner transcripts work by typing and speech and weekly read aloud uses narration", async ({page}) => {
  await installSpeechDouble(page);
  const medicines = await (await page.request.get("/api/medicines")).json();
  const metformin = medicines.find(m => m.name === "Metformin");
  await page.goto("/");
  const language = page.getByRole("combobox", {name:/Voice language/});
  await language.selectOption("hinglish");
  await expect(language).toHaveValue("hinglish");

  const expectReply = (transcript, intent, action) => Promise.all([
    page.waitForResponse(async response => {
      if (!response.url().endsWith("/api/voice/process") || !response.ok()) return false;
      return response.request().postDataJSON().transcript === transcript && (await response.json()).intent === intent;
    }),
    action(),
  ]);
  const input = page.getByRole("textbox",{name:/Text command/});
  await input.fill("किस दवा का स्टॉक कम है?");
  await expectReply("किस दवा का स्टॉक कम है?", "query_finishing_soon", () => input.press("Enter"));
  await expect(page.locator(".voice-controls")).toContainText("Metformin");

  await page.getByRole("button", {name:/Tap to speak/}).click();
  await expectReply("किस दवा का स्टॉक कम है?", "query_finishing_soon", () => page.evaluate(() => {
    window.voiceTest.recognition.onresult({results:[{isFinal:true,0:{transcript:"किस दवा का स्टॉक कम है?",confidence:1}}]});
  }));
  await expect(page.locator(".voice-controls")).toContainText("Metformin");
  await expect(page.locator(".transcript")).toContainText("100%");

  expect((await page.request.post("/api/medicines/" + metformin.id + "/stock", {data:{stock_count:13}})).ok()).toBeTruthy();
  await page.reload();
  await page.getByRole("navigation").getByRole("button",{name:/Summary/}).click();
  await expect(page.getByText(/upcoming doses excluded/)).toBeVisible();
  await page.getByRole("button",{name:/Read aloud/}).click();
  await expect.poll(() => page.evaluate(() => window.voiceTest.events.some(e =>
    e.startsWith("speak:hi-IN:") && e.includes("चार खुराकें अभी बाकी हैं") && e.includes("रिफ़िल") && !e.includes("%")
  ))).toBe(true);
  await page.getByRole("button",{name:/Demo tools/}).click();
  await page.getByRole("button",{name:/Louder/}).click();
  await page.getByRole("dialog").getByRole("button",{name:/Voice Reply/}).click();
  const later = "अभी नहीं अभी दवाई नहीं ली, बाद में लूँगी।";
  await expectReply(later, "dose_snooze", () => page.evaluate(transcript => {
    window.voiceTest.recognition.onresult({results:[{isFinal:true,0:{transcript,confidence:1}}]});
  }, later));
  const state = await (await page.request.get("/api/today")).json();
  expect(state.events.find(dose => dose.medicine_name === "Telma").status).toBe("snoozed");
  expect((await (await page.request.get("/api/medicines")).json()).find(m => m.name === "Telma").stock_count)
    .toBe(medicines.find(m => m.name === "Telma").stock_count);

});
