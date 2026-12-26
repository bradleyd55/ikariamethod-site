// Cloudflare Pages middleware for ikariamethod.com.
//
// 1. Markdown content negotiation: a GET/HEAD that prefers text/markdown in its
//    Accept header gets the page's Markdown copy (index.md beside each
//    index.html, built by tools/build_agent_files.py) with
//    Content-Type: text/markdown and Vary: Accept. Browsers keep getting HTML.
// 2. Real 404s: unknown paths get HTTP 404 (Pages serves 404.html for them).
//    Agents that ask for Markdown get a Markdown error body instead.
// 3. Repo-only folders (tools/, tests/, functions/) are never served.

const SITE = 'https://ikariamethod.com';
const PRIVATE = /^\/(tools|tests|functions|node_modules)(\/|$)|^\/(package(-lock)?\.json|\.gitignore)$/;
const MD_TYPE = 'text/markdown; charset=utf-8';
export const AGENT_LINKS = '</sitemap.xml>; rel="sitemap"; type="application/xml", </llms.txt>; rel="describedby"; type="text/plain"';

// Returns true when the Accept header ranks text/markdown above text/html.
export function prefersMarkdown(accept) {
  if (!accept) return false;
  let md = -1, html = -1, mdPos = -1, htmlPos = -1;
  accept.split(',').forEach((part, i) => {
    const [type, ...params] = part.trim().toLowerCase().split(';').map(s => s.trim());
    let q = 1;
    for (const p of params) if (p.startsWith('q=')) { const v = parseFloat(p.slice(2)); q = Number.isNaN(v) ? 0 : v; }
    if (type === 'text/markdown' || type === 'text/x-markdown') { if (q > md) { md = q; mdPos = i; } }
    else if (type === 'text/html' || type === 'application/xhtml+xml') { if (q > html) { html = q; htmlPos = i; } }
  });
  if (md <= 0) return false;
  if (html < 0) return true;
  return md > html || (md === html && mdPos < htmlPos);
}

// Markdown file for a page path, or null when the path isn't a page.
export function markdownPath(pathname) {
  if (pathname.endsWith('.md')) return pathname;
  if (pathname.endsWith('/index.html')) return pathname.slice(0, -'index.html'.length) + 'index.md';
  if (pathname.endsWith('/')) return pathname + 'index.md';
  const last = pathname.split('/').pop();
  if (last.includes('.')) return null; // an asset such as /assets/site.css
  return pathname + '/index.md';
}

export function notFoundMarkdown(pathname) {
  return `# 404: Page not found

There is no page at \`${pathname}\` on ikariamethod.com.

The Ikaria Method is nutrition and strength coaching for busy adults, delivered in the My Ikaria app. To find what you need:

- Home page: ${SITE}/ (also available as Markdown with Accept: text/markdown)
- About: ${SITE}/about/
- Contact: ${SITE}/contact/
- Free 7-Day Meal Starter: ${SITE}/start/
- Guide for AI agents: ${SITE}/llms.txt
- Sitemap: ${SITE}/sitemap.xml
- Member sign in: https://myikaria.ikariamethod.com/login/
`;
}

function markdownResponse(body, status, method) {
  return new Response(method === 'HEAD' ? null : body, {
    status,
    headers: {
      'Content-Type': MD_TYPE,
      'Vary': 'Accept',
      'Cache-Control': 'public, max-age=300',
      'X-Robots-Tag': 'noindex',
    },
  });
}

function addVary(res) {
  const type = res.headers.get('Content-Type') || '';
  if (!type.includes('text/html')) return res;
  const out = new Response(res.body, res);
  const vary = out.headers.get('Vary');
  if (!vary || !/\baccept\b/i.test(vary)) out.headers.set('Vary', vary ? `${vary}, Accept` : 'Accept');
  // Point agents at the machine-readable files from every page.
  if (!out.headers.has('Link')) out.headers.set('Link', AGENT_LINKS);
  return out;
}

export async function onRequest({ request, env, next }) {
  const url = new URL(request.url);
  const method = request.method;

  // One address: www.ikariamethod.com redirects to ikariamethod.com.
  if (url.hostname === 'www.ikariamethod.com') {
    url.hostname = 'ikariamethod.com';
    return Response.redirect(url.toString(), 301);
  }
  const wantsMd = (method === 'GET' || method === 'HEAD') && prefersMarkdown(request.headers.get('Accept'));

  if (PRIVATE.test(url.pathname)) {
    if (wantsMd) return markdownResponse(notFoundMarkdown(url.pathname), 404, method);
    const page = await env.ASSETS.fetch(new URL('/404.html', url));
    return addVary(new Response(page.body, { status: 404, headers: page.headers }));
  }

  if (wantsMd) {
    const mdPath = markdownPath(url.pathname);
    if (mdPath) {
      const asset = await env.ASSETS.fetch(new URL(mdPath, url));
      const type = asset.headers.get('Content-Type') || '';
      if (asset.status === 200 && !type.includes('text/html')) {
        return markdownResponse(await asset.text(), 200, method);
      }
    }
  }

  const res = await next();
  if (wantsMd && (res.status === 404 || res.status === 410)) {
    return markdownResponse(notFoundMarkdown(url.pathname), res.status, method);
  }
  if (url.pathname.endsWith('.md') && res.status === 200) {
    // Direct .md URLs: serve as Markdown, not the generic type Pages guesses.
    const out = new Response(res.body, res);
    out.headers.set('Content-Type', MD_TYPE);
    return out;
  }
  return addVary(res);
}
