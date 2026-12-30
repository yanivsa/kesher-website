const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const { chromium } = require('playwright');
const { ROOT, STATIC_ROUTES, isPublishable, blogRoute } = require('./content-policy.cjs');
const { publishedPrintableRoutes } = require('./printables-release.cjs');
const { loadPosts } = require('./load-posts.cjs');

const dist = path.join(ROOT, 'dist');
const posts = loadPosts();
const routes = [
  ...STATIC_ROUTES.filter(r => r !== '/'),
  ...publishedPrintableRoutes,
  ...new Set(posts.filter(isPublishable).flatMap(post => [blogRoute(post), `/blog/${post.slug || post.id}`])),
  '/'
];
const port = 4179;
const previewOrigins = [`http://127.0.0.1:${port}`, `http://localhost:${port}`];
let viteExitCode = null;
const vite = spawn(process.execPath, [
  path.join(ROOT, 'node_modules/vite/bin/vite.js'),
  'preview',
  '--host',
  '127.0.0.1',
  '--port',
  String(port),
  '--strictPort',
], { cwd: ROOT, stdio: 'inherit' });
vite.on('exit', (code) => {
  viteExitCode = code;
});

const waitForServer = async () => {
  for (let attempt = 0; attempt < 50; attempt += 1) {
    if (viteExitCode !== null) throw new Error(`Vite preview exited with code ${viteExitCode}`);
    try {
      const response = await fetch(`http://127.0.0.1:${port}/`);
      if (response.ok) return;
    } catch {
      // The preview server may still be starting; retry within the bounded loop.
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error('Vite preview did not start');
};

const stopVite = () => {
  if (!vite.killed && viteExitCode === null) vite.kill();
};

const hasNonAscii = (value) => /[^\x00-\x7F]/.test(value);

const normalizePreviewOrigins = (html) => previewOrigins.reduce(
  (normalized, origin) => normalized.split(origin).join(''),
  html,
);

const clientSnapshot = async (page) => {
  await page.evaluate(() => {
    document.getElementById('root')?.setAttribute('data-kesher-render', 'client-snapshot');
    // Preload the primary hero image in <head> so mobile LCP starts before CSS/JS parsing.
    const heroImg = document.querySelector('img[fetchpriority="high"]');
    const heroSrc = heroImg?.getAttribute('src');
    if (heroSrc && heroSrc.startsWith('/') && !document.querySelector(`link[rel="preload"][href="${heroSrc}"]`)) {
      const preload = document.createElement('link');
      preload.rel = 'preload';
      preload.as = 'image';
      preload.href = heroSrc;
      preload.setAttribute('fetchpriority', 'high');
      document.head.appendChild(preload);
    }
    // React's controlled <select> updates the live value property, but Chromium
    // does not serialize that property as an option[selected] attribute.
    // Persist the specialty selection for the static no-JS source as well.
    if (window.location.pathname.replace(/\/$/, '') === '/contact/parenting-coordination') {
      const select = document.querySelector('select[name="service"]');
      if (!(select instanceof HTMLSelectElement) || select.value !== 'parenting_coordination') {
        throw new Error('Specialty intake form did not preselect parenting coordination');
      }
      for (const option of select.options) {
        option.defaultSelected = option.value === 'parenting_coordination';
      }
    }
  });
  // Newer Vite builds may materialize runtime preload URLs against the preview
  // origin. That origin dies when prerender completes, so persisting it makes
  // the later preview/public HTML request dead localhost resources. Persist
  // root-relative asset URLs instead; public canonical URLs are unaffected.
  return normalizePreviewOrigins(await page.content());
};

const writeRoute = (route, html) => {
  if (route === '/') {
    fs.writeFileSync(path.join(dist, 'index.html'), html);
    return;
  }

  const clean = route.replace(/^\//, '');
  if (route.startsWith('/blog/') && hasNonAscii(route)) {
    // Cloudflare Pages pretty-URL lookup can fail for extensionless Unicode
    // paths backed only by <route>.html. Materialize a directory index so the
    // public Hebrew route always resolves (the controller follows the redirect
    // to the trailing-slash representation and verifies the expected title).
    const file = path.join(dist, clean, 'index.html');
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, html);
    return;
  }

  const file = path.join(dist, `${clean}.html`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, html);
};

(async () => {
  let browser;
  try {
    await waitForServer();
    browser = await chromium.launch();
    const page = await browser.newPage();
    await page.route(/\.(png|jpg|jpeg|webp|svg|gif|mp4|webm|woff2?)$/i, (route) => route.abort());
    await page.route(/(googletagmanager|google-analytics|calendly)\.com/, (route) => route.abort());

    for (const route of routes) {
      await page.goto(`http://127.0.0.1:${port}${route}`, { waitUntil: 'domcontentloaded' });
      await page.waitForSelector('#main-content h1');
      await page.waitForSelector('link[rel="canonical"]', { state: 'attached' });
      writeRoute(route, await clientSnapshot(page));
    }

    await page.goto(`http://127.0.0.1:${port}/__not-found__`, { waitUntil: 'domcontentloaded' });
    await page.waitForSelector('#main-content h1');
    await page.waitForSelector('meta[name="robots"][content*="noindex"]', { state: 'attached' });
    fs.writeFileSync(path.join(dist, '404.html'), await clientSnapshot(page));
  } finally {
    if (browser) await browser.close();
    stopVite();
  }
})().catch((error) => {
  console.error(error);
  stopVite();
  process.exit(1);
});
