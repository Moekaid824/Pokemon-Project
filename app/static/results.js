let notice = document.querySelector('#notice');
let token = notice.dataset.latest;
let busy = false;
let sending = false;

async function updateArena(response){
  if (!response.ok) {
    location.reload();
    return;
  }
  await window.showArena(response);
  notice = document.querySelector('#notice');
  token = notice.dataset.latest;
}

document.addEventListener('submit', async e=>{
  const form = e.target;
  if (!window.showArena || !form.matches('main form[method="post"]')) return;
  e.preventDefault();
  if (sending || form.inert) return;
  sending = true;
  const body = new FormData(form);
  if (e.submitter?.name) body.set(e.submitter.name,e.submitter.value);
  document.querySelector('main').inert = true;
  try {
    await updateArena(await fetch(form.getAttribute('action') || location.href,{method:'POST',body}));
  } catch {
    location.reload();
  } finally {
    sending = false;
    document.querySelector('main').inert = false;
  }
});
async function refresh() {
  if (sending || busy || document.hidden) return;
  busy = true;
  try {
    const previous = token;
    const response = await fetch(notice.dataset.url + '?after=' + token, {cache:'no-store'});
    if (response.redirected) {
      notice.hidden = false;
      notice.textContent = 'Session ended. Sign in again.';
      return;
    }
    if (response.status === 204 || !response.ok) return;
    const data = await response.json();
    if (notice.dataset.page === 'main.battle') {
      if (sending || previous!==token) return;
      const page = await fetch(location.href, {cache:'no-store'});
      if (sending || previous!==token) return;
      sending = true;
      document.querySelector('main').inert=true;
      try { await updateArena(page); }
      finally { sending=false; document.querySelector('main').inert=false; }
      return;
    }
    if (notice.dataset.page === 'main.home' && data.history.length) {
      const page = await fetch(location.href, {cache:'no-store'});
      const html = new DOMParser().parseFromString(await page.text(), 'text/html');
      const history = html.getElementById('history');
      if (history) window.leagueReplace(document.getElementById('history'),history);
      for (const selector of ['.skyline','.hub','.milestones']) {
        const section=html.querySelector(selector);
        const old = document.querySelector(selector);
        if (section && old) window.leagueReplace(old,section);
      }
    }
    notice.textContent = data.message + ' → Battle';
    notice.hidden = false;
    token = data.token;
  } catch {
    // Retry at the next interval.
  } finally {
    busy = false;
  }
}
setInterval(refresh, 1000);
document.addEventListener('visibilitychange', refresh);
window.addEventListener('pageshow', refresh);
