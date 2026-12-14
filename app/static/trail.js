// Plain form submissions still work without JavaScript.
(() => {
  const feedback=document.getElementById('trailfeedback');
  let busy=false, hide;
  function report(text){
    clearTimeout(hide);
    feedback.textContent=text;
    feedback.hidden=!text;
    hide=setTimeout(()=>feedback.hidden=true,6500);
  }
  feedback.onclick=()=>feedback.hidden=true;
  function enabled(){
    return document.body.classList.contains('moving') &&
      !matchMedia('(prefers-reduced-motion: reduce)').matches;
  }
  function marker(form,from){
    const map=form.querySelector('.coast');
    if(!map) return;
    const points=map.querySelectorAll('a');
    const dest=points[Number(form.dataset.pos)%4];
    const pin=document.createElement('i');
    pin.className='traveller';
    pin.setAttribute('aria-hidden','true');
    pin.style.background='url("/static/traveller.svg") center/contain no-repeat';
    pin.style.left=dest.style.left;
    pin.style.top=dest.style.top;
    map.append(pin);
    if(enabled() && from && from!==dest){
      pin.animate([{left:from.style.left,top:from.style.top},{left:dest.style.left,top:dest.style.top}],
                  {duration:720,easing:'ease-in-out'});
    }
  }
  marker(document.querySelector('.trail'));
  document.addEventListener('change',e=>{
    if(e.target.name!=='gear') return;
    const btn=e.target.form.querySelector('[data-chance]');
    if(btn.disabled) return;
    const extra={net:20,snare:100,'':0}[e.target.value];
    btn.textContent='Catch · '+Math.min(100,Number(btn.dataset.chance)+extra)+'%';
  });
  async function animateTurn(old,action){
    if(!enabled() || !old.querySelector('.wild') || action==='leave') return;
    const target=old.querySelector('.wild>div:last-child');
    if(action.startsWith('swap-')){
      await old.querySelector('.wild>div').animate([{}, {opacity:0,translate:'-24px 0'}],240).finished;
    }else if(action==='catch'){
      const orb=document.createElement('span');
      orb.className='capture-ring';
      target.append(orb);
      await orb.animate([{transform:'translate(-120%,60%) scale(.25)'},{transform:'scale(1.1)',offset:.5},
        {transform:'scale(.7) rotate(140deg)',opacity:0}],{duration:620}).finished;
      orb.remove();
    }else{
      const actor=old.querySelector('.wild img');
      actor?.animate([{}, {translate:'24px -6px'},{}],280);
      await target.animate([{}, {translate:'10px 0'},{}],{duration:200,delay:100}).finished;
    }
  }
  async function depart(form,button){
    if(!enabled() || document.hidden || !form.animate) return;
    const map=form.querySelector('.coast');
    const point=map?.querySelectorAll('a')[Number(button.value)%4];
    if(point){
      map.style.transformOrigin=point.style.left+' '+point.style.top;
      map.animate([{}, {transform:'scale(1.055)'}],{duration:260,easing:'ease-in',fill:'forwards'});
    }
    await form.animate([{opacity:1},{opacity:0}],{duration:260,fill:'forwards'}).finished;
  }
  function arrive(form){
    if(!enabled() || document.hidden || !form.animate) return;
    const field=form.querySelector('.wild');
    form.animate([{opacity:0},{opacity:1}],{duration:320,easing:'ease-out'});
    field?.animate([{transform:'translateY(12px) scale(.97)'},{transform:'none'}],
                   {duration:440,easing:'cubic-bezier(.2,.85,.3,1)'});
    field?.querySelectorAll(':scope > div').forEach((side,i)=>{
      side.animate([{opacity:0,translate:(i?24:-24)+'px 0'},{opacity:1,translate:'0 0'}],
                   {duration:390,delay:70,fill:'backwards',easing:'ease-out'});
    });
  }
  document.addEventListener('submit',async e=>{
    const form=e.target, button=e.submitter;
    if(!form.matches('.trail') || !button || !window.fetch) return;
    e.preventDefault();
    if(busy) return;
    busy=true;
    window.trailAudio?.unlock();
    const body=new FormData(form);
    body.set(button.name,button.value);
    form.setAttribute('aria-busy','true');
    const key=button.value;
    const starting=!form.querySelector('.wild');
    const label=button.textContent;
    if(starting) button.textContent='Traveling…';
    try{
      const res=await fetch(location.href,{method:'POST',body});
      if(!res.ok) throw new Error();
      const page=new DOMParser().parseFromString(await res.text(),'text/html');
      const fresh=page.querySelector('.trail');
      if(!fresh){ location.assign(res.url);return; }
      const messages=[...page.querySelectorAll('main > .alert')].map(el=>el.textContent);
      if(form.querySelector('.wild') && form.elements.revision.value!==fresh.elements.revision.value){
        window.trailAudio?.action(key,fresh.querySelector('.wild')?.dataset.effect);
        await animateTurn(form,key).catch(()=>{});
      }
      if(starting && fresh.querySelector('.wild')){
        await depart(form,button).catch(()=>{});
      }
      const before=window.scrollY;
      const index=Number(form.dataset.pos)%4;
      const wasWild=!!form.querySelector('.wild');
      const active=!!fresh.querySelector('.wild');
      const anchor=wasWild && active ? button.getBoundingClientRect().top : null;
      if(wasWild) fresh.style.minHeight=Math.min(form.offsetHeight,innerHeight-form.getBoundingClientRect().top)+"px";
      form.replaceWith(fresh);
      const outcome=['won','caught','lost'].find(k=>page.querySelector('.trail-'+k));
      window.trailAudio?.sync(fresh,outcome,wasWild);
      if(active && key.startsWith('swap-') && enabled()){
        fresh.querySelector('.wild>div').animate([{opacity:.3,translate:'-18px 0'},{}],260);
      }
      history.replaceState(null,'',res.url);
      marker(fresh,fresh.querySelectorAll('.coast a')[index]);
      const next=[...fresh.querySelectorAll('button')].find(b=>b.name===button.name && b.value===key);
      if(next && !next.disabled) next.focus({preventScroll:true});
      const offset=anchor!==null && next ? next.getBoundingClientRect().top-anchor : 0;
      window.scrollTo({top:before+offset,behavior:'instant'});
      if(active!==wasWild) arrive(fresh);
      report(messages.join('  '));
    }catch{
      report('Could not confirm the turn. Refresh to check your saved progress.');
    }finally{
      if(starting && form.isConnected) button.textContent=label;
      busy=false;
      form.removeAttribute('aria-busy');
    }
  });
})();
