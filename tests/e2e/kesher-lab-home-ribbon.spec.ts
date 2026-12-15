import { test, expect, chromium } from '@playwright/test';
test('home ribbon static default, no initial 3D network and WebGL fallback',async ({page})=>{
 const assets:string[]=[];page.on('request',r=>assets.push(r.url()));
 await page.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(this:HTMLCanvasElement,...args:Parameters<typeof original>){return String(args[0]).startsWith('webgl')?null:Reflect.apply(original,this,args);} as typeof original;});
 await page.goto('/');const ribbon=page.getByTestId('home-brand-ribbon');await expect(ribbon.locator('svg')).toBeVisible();
 await expect(ribbon.locator('canvas')).toHaveCount(0);expect(assets.filter(a=>/\/assets\/[^/]*(?:RibbonScene|RelationshipScene|GuideScene|three|react-three-fiber)[^/]*\.js/i.test(a))).toEqual([]);
 await ribbon.getByRole('button',{name:'הצגת המחשת הקשר בתלת־ממד'}).click();await expect(ribbon.getByRole('status')).toContainText('תלת־ממד אינו זמין');
});
test('home ribbon actual 3D, motion opt-in and reduced motion',async ()=>{
 const browser=await chromium.launch({args:['--enable-unsafe-swiftshader','--use-angle=swiftshader']});
 try{
  const page=await browser.newPage({reducedMotion:'no-preference'});await page.goto('http://127.0.0.1:4173/');
  const ribbon=page.getByTestId('home-brand-ribbon');await ribbon.getByRole('button',{name:'הצגת המחשת הקשר בתלת־ממד'}).click();
  const canvas=ribbon.locator('canvas');await expect(canvas).toBeVisible({timeout:15000});await expect.poll(()=>canvas.evaluate(el=>el.width*el.height)).toBeGreaterThan(0);
  const start=ribbon.getByRole('button',{name:'הפעלת ההנפשה'});await start.click();await expect(ribbon.getByRole('button',{name:'השהיית ההנפשה'})).toHaveAttribute('aria-pressed','true');
  await page.emulateMedia({reducedMotion:'reduce'});await expect(ribbon.getByText('המחשה ללא תנועה בהתאם להעדפת המכשיר.')).toBeVisible();await expect(ribbon.getByRole('button',{name:'השהיית ההנפשה'})).toHaveCount(0);
  await ribbon.getByRole('button',{name:'חזרה להמחשה רגילה'}).click();await expect(canvas).toHaveCount(0);
 }finally{await browser.close();}
});
