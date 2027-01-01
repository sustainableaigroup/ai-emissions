// Password page for the explorer before launch. Cloudflare Pages runs this file for every request.
// The password is the SITE_PASSWORD secret in the Pages project. Without it the site stays closed.
// To launch, delete this file (explorer/README.md, "Launch").

const COOKIE = '__Host-explorer';
const DAYS = 30;
const OPEN = /^\/(favicon\.svg|logo\.svg|bg\.jpg|fonts\/[\w.-]+)$/;
const enc = new TextEncoder();

async function sign(password, text) {
  const key = await crypto.subtle.importKey('raw', enc.encode(password), {name: 'HMAC', hash: 'SHA-256'}, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(text)));
}
const hex = bytes => [...bytes].map(b => b.toString(16).padStart(2, '0')).join('');

// Compares in constant time. Both sides are hashed first, so their lengths always match.
async function same(password, a, b) {
  const [x, y] = await Promise.all([sign(password, 'compare:' + a), sign(password, 'compare:' + b)]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

async function signedIn(request, password) {
  const m = (request.headers.get('Cookie') || '').match(/(?:^|;\s*)__Host-explorer=(\d+)\.([0-9a-f]{64})/);
  return !!m && Number(m[1]) > Date.now() && same(password, m[2], hex(await sign(password, 'session:' + m[1])));
}

const page = (message, status) => new Response(`<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Sustainable AI Group</title>
<link rel="icon" type="image/svg+xml" href="/favicon.svg"><link rel="stylesheet" href="/fonts/fonts.css">
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:20px;background:#EE7A4B url("/bg.jpg") center/cover no-repeat fixed;font:400 16px/1.5 'DM Sans',sans-serif;color:#242424}
main{width:100%;max-width:400px;background:#F5F1E9;border-radius:28px;padding:36px 32px 32px;box-shadow:0 24px 70px rgba(3,56,69,.22)}
img{height:48px;display:block;margin-bottom:22px}h1{margin:0 0 6px;font:600 24px/1.25 Inter,sans-serif;letter-spacing:-.02em;color:#033845}p{margin:0 0 20px}
label{display:block;font-weight:500;margin-bottom:6px}input{width:100%;font:inherit;padding:11px 14px;border:1px solid #819CA2;border-radius:12px;background:#FFF;color:inherit}
button{width:100%;margin-top:12px;font:600 16px/1.3 Inter,sans-serif;padding:13px;border:0;border-radius:12px;background:#2B6572;color:#FFF;cursor:pointer}button:hover{background:#033845}
:focus-visible{outline:3px solid #F2A74C;outline-offset:2px}.err{margin:10px 0 0;color:#9B3D16;font-weight:500}
</style></head><body><main><img src="/logo.svg" alt="Sustainable AI Group">
<h1>This page isn’t public yet</h1>${status === 503 ? `<p style="margin:0">${message}</p>` : `<p>Enter the password to see the preview.</p>
<form method="post" action="/"><label for="p">Password</label><input id="p" name="password" type="password" autocomplete="current-password" required autofocus${message ? ' aria-describedby="e" aria-invalid="true"' : ''}>
${message ? `<p class="err" id="e" role="alert">${message}</p>` : ''}<button>Open</button></form>`}</main></body></html>`, {
  status,
  headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex', 'Referrer-Policy': 'same-origin', 'X-Frame-Options': 'DENY'},
});

export default {
  async fetch(request, env) {
    const url = new URL(request.url), password = env.SITE_PASSWORD;
    if (OPEN.test(url.pathname)) return env.ASSETS.fetch(request);
    if (!password) return page('The password hasn’t been set up.', 503);

    if (request.method === 'POST') {
      let given = '';
      try { given = String((await request.formData()).get('password') || ''); } catch {}
      if (!(await same(password, given, password))) return page('That password isn’t right.', 401);
      const until = Date.now() + DAYS * 864e5;
      return new Response(null, {status: 303, headers: {
        Location: '/', 'Cache-Control': 'no-store',
        'Set-Cookie': `${COOKIE}=${until}.${hex(await sign(password, 'session:' + until))}; Path=/; Max-Age=${DAYS * 86400}; HttpOnly; Secure; SameSite=Lax`,
      }});
    }
    if (!(await signedIn(request, password))) return page('', 401);

    const res = await env.ASSETS.fetch(request), out = new Response(res.body, res);
    out.headers.set('Cache-Control', 'private, no-store');
    out.headers.set('X-Robots-Tag', 'noindex');
    return out;
  },
};
