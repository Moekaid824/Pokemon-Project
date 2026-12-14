// Keep one position per trainer and page in this browser tab. Filters, pagination
// and POST redirects share a pathname. Explicit links to a section take priority.
(() => {
  const key='league-position:'+document.currentScript.dataset.trainer+':'+location.pathname;
  let saved=0;
  try { saved=Number(sessionStorage.getItem(key)) || 0; } catch {}
  function save(){
    try { sessionStorage.setItem(key,String(Math.max(0,window.scrollY))); } catch {}
  }
  window.addEventListener('pagehide',save);
  function restore(y){
    window.scrollTo({top:y,behavior:'instant'});
  }
  // For in-place updates, measure immediately before replacing the content.
  window.leagueReplace=(previous,fresh)=>{
    const y=window.scrollY;
    // The waiting state hides controls and can shorten the arena between turns.
    if(previous.matches('main') && previous.querySelector('.field') && fresh.querySelector('.field')){
      fresh.style.minHeight=Math.max(0,innerHeight-previous.getBoundingClientRect().top)+'px';
      fresh.style.overflowAnchor='none';
    }
    previous.replaceWith(fresh);
    restore(y);
  };
  if(!saved || location.hash) return;
  if('scrollRestoration' in history) history.scrollRestoration='manual';
  let touched=false;
  for(const type of ['pointerdown','wheel','touchstart','keydown']){
    window.addEventListener(type,()=>{touched=true;},{once:true,passive:true});
  }
  restore(saved);
  window.addEventListener('load',()=>{
    if(!touched) restore(saved);
    // Show feedback for purchases, lineup changes etc. even below the fold.
    const alerts=[...document.querySelectorAll('main > .alert')];
    if(!alerts.some(a=>a.getBoundingClientRect().bottom<0)) return;
    const toast=document.createElement('div');
    toast.className='position-feedback';
    toast.textContent=alerts.map(a=>a.textContent.trim()).join(' · ');
    document.body.append(toast);
    toast.onclick=()=>toast.remove();
    setTimeout(()=>toast.remove(),5200);
  },{once:true});
})();
