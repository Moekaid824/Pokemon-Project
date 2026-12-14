(() => {
  const count = document.querySelector('#incoming');
  const banner = document.querySelector('#trade-alert');
  if (!count || !banner) return;
  async function check() {
    try {
      if (document.hidden) return;
      const response = await fetch('/trades/updates', {cache:'no-store'});
      if (!response.ok || response.redirected) return;
      const {incoming,revision} = await response.json();
      count.hidden = !incoming;
      count.textContent = incoming;
      banner.hidden = !incoming;
      banner.textContent = incoming + ' incoming trade offer' + (incoming===1?'':'s') + ' · Review →';
      const panel = document.querySelector('#offers');
      if (panel && Number(panel.dataset.revision)!==revision) {
        const page = await fetch(location.href,{cache:'no-store'});
        const doc = new DOMParser().parseFromString(await page.text(),'text/html');
        const updated = doc.querySelector('#offers');
        if (updated && Number(updated.dataset.revision)>Number(panel.dataset.revision)) {
          const pending = new Set([...panel.querySelectorAll('[data-state="pending"]')]
            .map(row => row.dataset.trade));
          const changes = [...updated.querySelectorAll('[data-trade]')]
            .map(row => row.dataset)
            .filter(row => pending.has(row.trade) && row.state !== 'pending');
          const completed = changes.some(row => row.state === 'accepted');
          if (changes.length) {
            document.querySelector('.trade-sent')?.remove();
            const result = document.querySelector('#trade-result');
            result.className = 'alert';
            result.textContent = changes.map(row => row.state === 'accepted'
              ? 'Trade complete. You received ' + row.received + ' from ' + row.peer + '.'
              : 'Trade with ' + row.peer + ' ' + row.state + '.').join(' ');
          }
          window.leagueReplace(panel,updated);
          const editor = document.querySelector('.exchange');
          if (editor && completed) window.leagueReplace(editor,doc.querySelector('.exchange'));
        }
      }
    } catch { /* Retry on the next poll after connectivity returns. */ }
    finally { setTimeout(check,4000); }
  }
  check();
})();
