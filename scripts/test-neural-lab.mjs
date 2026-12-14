import assert from 'node:assert/strict';
import {existsSync,mkdirSync} from 'node:fs';
import puppeteer from 'puppeteer';
const executablePath=[`${process.env.PROGRAMFILES}/Google/Chrome/Application/chrome.exe`,`${process.env['PROGRAMFILES(X86)']}/Microsoft/Edge/Application/msedge.exe`,puppeteer.executablePath()].find(p=>p&&existsSync(p));
const browser=await puppeteer.launch({headless:true,executablePath});
mkdirSync('artifacts/neural-lab',{recursive:true});
try{
 const page=await browser.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.setViewport({width:1440,height:1000});await page.goto(process.env.ROOH_SMOKE_URL||'http://localhost:3001',{waitUntil:'networkidle2',timeout:90000});
 const styles=await page.$$eval('link[rel=stylesheet]',links=>links.map(link=>link.href));
 for(const url of styles){const response=await fetch(url);assert.equal(response.status,200,`Stylesheet failed: ${url}`)}
 const viewport=await page.evaluate(()=>({background:getComputedStyle(document.body).backgroundColor,height:document.querySelector('.rooh-shell').getBoundingClientRect().height,viewport:innerHeight,overflow:document.documentElement.scrollHeight>innerHeight}));
 assert.equal(viewport.height,viewport.viewport,'Laboratory must fill viewport');assert.equal(viewport.overflow,false,'Page must not overflow viewport');assert.notEqual(viewport.background,'rgba(0, 0, 0, 0)','Global CSS must load');
 await page.waitForSelector('.limited-entry');await page.screenshot({path:'artifacts/neural-lab/entry.png'});await page.click('.limited-entry');await page.waitForSelector('.entry-active');
 await page.waitForFunction(()=>document.querySelector('.telemetry')?.textContent.includes('FPS'));
 console.log('Measured telemetry:',await page.$eval('.telemetry',e=>e.textContent));
 await page.screenshot({path:'artifacts/neural-lab/laboratory.png'});
 await page.click('.console-tabs button:nth-child(3)');await page.click('.workspace-links button');await page.waitForSelector('.spatial-panel');
 await page.focus('.panel-handle');const left=await page.$eval('.spatial-panel',e=>e.style.left);await page.keyboard.press('ArrowRight');assert.notEqual(await page.$eval('.spatial-panel',e=>e.style.left),left);
 await page.click('[aria-label="Minimize panel"]');await page.waitForSelector('[aria-label="Restore panel"]');await page.click('[aria-label="Restore panel"]');
 await page.$eval('[aria-label="Close panel"]',e=>e.click());await page.waitForSelector('.spatial-panel',{hidden:true});
 await page.click('.environment-switch button:nth-child(2)');await page.screenshot({path:'artifacts/neural-lab/command.png'});
 await page.click('.environment-switch button:nth-child(3)');await page.waitForFunction(()=>!document.querySelector('canvas'));assert.equal(await page.evaluate(()=>localStorage.getItem('rooh:environment')),'minimal');
 await page.setViewport({width:390,height:844});await page.screenshot({path:'artifacts/neural-lab/mobile.png'});
 const bounds=await page.$eval('.command-dock',e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right}});assert(bounds.left>=0&&bounds.right<=390);
 assert.deepEqual(errors,[]);console.log('PASS: measured FPS, panel keyboard movement, minimize/restore/close, environment modes, persistence, mobile dock, zero runtime errors');
}finally{await browser.close()}
