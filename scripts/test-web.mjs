import assert from "node:assert/strict";
import {existsSync} from "node:fs";
import puppeteer from "puppeteer";

const executablePath = process.env.ROOH_TEST_BROWSER || [
  `${process.env.PROGRAMFILES}/Google/Chrome/Application/chrome.exe`,
  `${process.env["PROGRAMFILES(X86)"]}/Microsoft/Edge/Application/msedge.exe`,
  puppeteer.executablePath(),
].find(path => path && existsSync(path));
const browser = await puppeteer.launch({headless:true, ...(executablePath ? {executablePath} : {})});
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.setViewport({width:1440,height:1000});
  const response = await page.goto(process.env.ROOH_SMOKE_URL || "http://localhost:3000", {waitUntil:"domcontentloaded",timeout:60000});
  assert.equal(response.status(),200);
  await page.waitForSelector(".permission-gateway", {timeout:60000});
  await page.waitForFunction(() => document.querySelector("canvas")?.width > 0, {timeout:60000});
  await page.locator(".limited-entry").click();
  await page.waitForSelector(".entry-active", {timeout:15000});
  await new Promise(resolve => setTimeout(resolve,3000));
  assert.deepEqual(errors, [], "Browser runtime errors");
  console.log("PASS: activation gateway, WebGL scene, active workspace, zero browser runtime errors");
} finally {
  await browser.close();
}
