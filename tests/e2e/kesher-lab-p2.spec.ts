import { test, expect, chromium } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
test('balance has five discussion prompts, keyboard control and no scoring', async ({page})=>{
 await page.goto('/tools');await page.getByRole('link',{name:'לתרגול איזון זוגי',exact:true}).click();
 const area=page.getByRole('region',{name:'חמש שאלות לשיחה זוגית',exact:true});await expect(area).toBeVisible();
 await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com/tools/couple-balance');
 for(const title of ['עומס ואחריות','הקשבה ותמיכה','זמן ביחד ולחוד','החלטות משותפות','הערכה והכרה']){
  const b=area.getByRole('button',{name:title,exact:true});await b.focus();await page.keyboard.press('Space');await expect(b).toHaveAttribute('aria-pressed','true');await expect(area.getByRole('heading',{name:title,exact:true})).toBeVisible();
 }
 await area.getByRole('button',{name:'חזרה לנושא הראשון'}).click();await expect(area.getByRole('button',{name:'עומס ואחריות',exact:true})).toHaveAttribute('aria-pressed','true');
 const violations=await new AxeBuilder({page}).include('#main-content').withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();expect(violations.violations.filter(v=>v.impact==='serious'||v.impact==='critical')).toEqual([]);
});
test('journey four steps, boundaries and reset',async ({page})=>{
 await page.goto('/tools/change-journey');const area=page.getByRole('region',{name:'ארבע תחנות להיכרות עם הדרך'});
 await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href','https://kesher.saharoni.com/tools/change-journey');
 const next=area.getByRole('button',{name:'לתחנה הבאה'}),prev=area.getByRole('button',{name:'לתחנה הקודמת'});
 await expect(prev).toBeDisabled();for(let i=2;i<=4;i++){await next.click();await expect(area.getByRole('heading',{name:new RegExp('תחנה '+i+':')})).toBeVisible();}
 await expect(next).toBeDisabled();await prev.click();await expect(area.getByRole('heading',{name:/תחנה 3:/})).toBeVisible();await area.getByRole('button',{name:'חזרה להתחלה'}).click();await expect(prev).toBeDisabled();
});
test('P2 static access and WebGL fallback',async ({page,browser})=>{
 await page.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(this:HTMLCanvasElement,...args:Parameters<typeof original>){return String(args[0]).startsWith('webgl')?null:Reflect.apply(original,this,args);} as typeof original;});
 const ctx=await browser.newContext({javaScriptEnabled:false});try{const staticPage=await ctx.newPage();
 for(const [slug,summary] of [['couple-balance','כל השאלות לקריאה גם ללא המחשה'],['change-journey','כל ארבע התחנות לקריאה']]){
  await staticPage.goto('http://127.0.0.1:4173/tools/'+slug);await staticPage.getByText(summary,{exact:true}).click();await expect(staticPage.locator('details[open]')).toBeVisible();
  await page.goto('/tools/'+slug);const visual=page.getByTestId('lab-guide-visual');await expect(visual.locator('canvas')).toHaveCount(0);await visual.getByRole('button',{name:'הצגת המחשה בתלת־ממד'}).click();await expect(visual.getByRole('status')).toContainText('תלת־ממד אינו זמין');
 }
 }finally{await ctx.close();}
});
test('P2 actual 3D with reduced motion',async ()=>{
 const browser=await chromium.launch({args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});try{const page=await browser.newPage({reducedMotion:'reduce'});
 for(const slug of ['couple-balance','change-journey']){
  await page.goto('http://127.0.0.1:4173/tools/'+slug);const visual=page.getByTestId('lab-guide-visual');await expect(visual.locator('canvas')).toHaveCount(0);await visual.getByRole('button',{name:'הצגת המחשה בתלת־ממד'}).click();const canvas=visual.locator('canvas');await expect(canvas).toBeVisible({timeout:15000});await expect.poll(()=>canvas.evaluate(el=>el.width*el.height)).toBeGreaterThan(0);await visual.getByRole('button',{name:'חזרה להמחשה רגילה'}).click();await expect(canvas).toHaveCount(0);
 }
 }finally{await browser.close();}
});
