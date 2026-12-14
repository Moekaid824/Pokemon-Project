// Keep one audio context through turn updates. Sound starts only on user interaction.
(() => {
  const prefs = {sound:false, music:false, motion:!matchMedia('(prefers-reduced-motion: reduce)').matches};
  for (const key in prefs) {
    try {
      const saved = localStorage.getItem('league-'+key);
      if (saved != null) prefs[key] = saved === 'true';
    } catch {}
  }
  let ctx, beat=0;
  function unlock(){
    if (!prefs.music && !prefs.sound) return;
    if (!window.AudioContext) return;
    ctx ||= new AudioContext();
    if (ctx.state === 'suspended') ctx.resume().catch(()=>{});
  }
  function tone(hz, end, duration, delay=0, type='sine', volume=.04){
    if (!ctx || ctx.state!=='running' || document.hidden) return;
    const osc=ctx.createOscillator(), gain=ctx.createGain(), t=ctx.currentTime+delay;
    osc.type=type;
    osc.frequency.setValueAtTime(hz,t);
    osc.frequency.exponentialRampToValueAtTime(end,t+duration);
    gain.gain.setValueAtTime(.0001,t);
    gain.gain.exponentialRampToValueAtTime(volume,t+.012);
    gain.gain.exponentialRampToValueAtTime(.0001,t+duration);
    osc.connect(gain).connect(ctx.destination);
    osc.start(t); osc.stop(t+duration+.02);
  }
  // Original patterns. Short result themes finish on their own.
  const themes={
    battle:[[110,87.31,130.81,98],[2,3,4,3,6,4,3,4]],
    victory:[[130.81,174.61,196,261.63],[2,2.52,3,4,3,4,5.04,6]],
    defeat:[[146.83,130.81,110,82.41],[3,2.38,2,1.5,2,0,1.5,0]]
  };
  let scene='';
  setInterval(()=>{
    const next=document.querySelector('.field')?'battle':
      document.querySelector('.victory')?'victory':document.querySelector('.defeat')?'defeat':'';
    if (scene!==next){scene=next;beat=0;}
    if (!prefs.music || !scene || document.hidden || ctx?.state!=='running') return;
    if (scene!=='battle' && beat>=32) return;
    const [roots,melody]=themes[scene];
    const bass=roots[Math.floor(beat/8)%4],note=bass*melody[beat%8];
    if(note) tone(note,note,.23,0,'triangle',.026);
    if (!(beat%4)) tone(bass,bass,.61,0,'sine',.036);
    if (scene==='battle' && beat%4===2) tone(115,48,.09,0,'sine',.022);
    if (scene==='victory' && beat%2===0) tone(note*1.5,note*1.5,.27,.05,'sine',.012);
    beat++;
  },210);
  const reduced=matchMedia('(prefers-reduced-motion: reduce)');
  reduced.addEventListener('change',sync);
  function sync(){
    document.body.classList.toggle('moving',prefs.motion && !reduced.matches);
    document.querySelectorAll('[data-opt]').forEach(btn=>{
      const k=btn.dataset.opt;
      const limited=k==='motion' && reduced.matches;
      btn.disabled=limited;
      btn.setAttribute('aria-pressed',String(!limited && prefs[k]));
      if(limited){btn.textContent='Motion off (system)';return;}
      btn.textContent=k[0].toUpperCase()+k.slice(1)+' '+(prefs[k]?'on':'off');
    });
  }
  document.addEventListener('click',e=>{
    const button=e.target.closest('[data-opt]');
    if (button) {
      const k=button.dataset.opt;
      prefs[k]=!prefs[k];
      if (k==='music') beat=0;
      try {localStorage.setItem('league-'+k,String(prefs[k]));} catch {}
      sync();
    }
    unlock();
    if (button && prefs.sound) tone(520,780,.15);
  });
  sync();

  const wait=ms=>new Promise(done=>setTimeout(done,ms));
  function spark(field,x,y,size,color,path,time,delay=0,label=''){
    const item=document.createElement('i');
    item.className='fx'+(label?' text':'');
    item.textContent=label;
    item.style.cssText='left:'+x+'px;top:'+y+'px;width:'+size+'px;height:'+size+'px;--fx:'+color;
    field.append(item);
    item.animate(path,{duration:time,delay,fill:'both',easing:'ease-out'}).onfinish=()=>item.remove();
  }
  function react(field,ev,actor,target){
    const sprites=field.querySelectorAll('.sprite');
    const direction=actor===0?1:-1;
    function play(index,frames,duration,delay=0,fill='none'){
      sprites[index].querySelector('img')?.animate(frames,{duration,delay,fill,easing:'ease-in-out'});
    }
    if(ev.effect==='swap'){
      play(actor,[{opacity:1},{transform:'translateY(-20px) scale(.15)',opacity:0}],350,180,'forwards');
    } else if(ev.effect==='heal'||ev.effect==='rest'){
      play(actor,[{}, {translate:'0 -16px',filter:'drop-shadow(0 0 16px #57ffbd) brightness(1.5)'},{}],560);
    } else if(ev.effect==='hit'||ev.effect==='miss'){
      play(actor,[{}, {translate:-direction*9+'px 3px',offset:.2},
        {translate:direction*36+'px -8px',rotate:direction*9+'deg',offset:.46},{}],440);
      const dodge=ev.effect==='miss';
      play(target,[{}, {translate:direction*(dodge?30:18)+'px '+(dodge?-24:0)+'px',
        filter:dodge?'none':'brightness(2.1)'},{translate:-direction*7+'px 0'},{}],260,185);
      if(ev.knockout) play(target,[{}, {translate:'0 35px',scale:'.45',opacity:0}],210,440,'forwards');
    }
  }
  async function effects(next){
    const before=document.querySelector('#event'), after=next.querySelector('#event');
    const field=document.querySelector('.field');
    if (!field || !after || !before || before.dataset.id!==after.dataset.id ||
        after.dataset.round===before.dataset.round) return;
    const ev=JSON.parse(after.dataset.event);
    const hit=ev.effect==='hit', heal=ev.effect==='heal', miss=ev.effect==='miss';
    const card=ev.side===Number(after.dataset.side)?0:1;
    const receiver=hit||miss?1-card:card;
    const styles={
      fire:['#ff9962','▲'], water:['#70dcff','◉'], electric:['#fff074','ϟ'],
      ice:['#bbf9ff','❄'], poison:['#f99eff','○'], grass:['#91ff86','❧'],
      psychic:['#fc97fc','◎'], dragon:['#b49bff','✦'], steel:['#d9f1ff','◆'],
      ground:['#ffbf75','▪'], rock:['#d9b07a','⬟'], bug:['#aff681','✳'],
      ghost:['#ccaeff','◌'], flying:['#c7eaff','≋'], fairy:['#ffbadc','✧'],
      fighting:['#ff835d','✷'], dark:['#bfc2fc','☾'], normal:['#fff','✵']
    };
    const [color,glyph]=styles[ev.kind] || [heal?'#62ffba':'#ffe998','✦'];
    if (prefs.sound) {
      if (hit) {tone(640,130,.19);tone(160,40,.26,.18,'triangle',.12);}
      else if (miss) tone(360,100,.18);
      else {tone(390,520,.18);tone(520,780,.2,.11);}
    }
    if (!prefs.motion || matchMedia('(prefers-reduced-motion: reduce)').matches || !field.animate) return;
    react(field,ev,card,receiver);
    if(hit) window.elementArc?.(field,ev.kind,card,receiver,440);
    const bounds=field.getBoundingClientRect();
    const points=[...field.querySelectorAll('.sprite')].map(node=>{
      const r=node.getBoundingClientRect();
      return [r.x+r.width/2-bounds.x,r.y+r.height/2-bounds.y];
    });
    const [x,y]=points[receiver], [sx,sy]=points[card];
    if (hit || heal) {
      const radius=ev.knockout?85:ev.critical?65:43;
      const ring=document.createElement('span');
      ring.className='impact';
      ring.setAttribute('aria-hidden','true');
      Object.assign(ring.style,{position:'absolute',left:x-radius+'px',top:y-radius+'px',
        width:2*radius+'px',height:2*radius+'px',border:'3px solid '+color,borderRadius:'50%',
        pointerEvents:'none',zIndex:5});
      field.append(ring);
      ring.animate([{transform:'scale(.2)',opacity:.95},{transform:'scale(1)',opacity:0}],
        {duration:340,delay:hit?155:0,easing:'ease-out',fill:'both'}).onfinish=()=>ring.remove();
      if (ev.knockout) spark(field,x-28,y+32,0,'#ffe482',[{opacity:0},{opacity:1,offset:.2},
          {transform:'translateY(-12px)',opacity:0}],410,215,'KO');
    }
    if(hit && ev.kind!=='neutral'){
      for(let j=0;j<6;j++){
        const a=Math.PI*j/3;
        const dx=44*Math.cos(a),dy=36*Math.sin(a);
        const height=ev.kind==='electric'?(j%2?26:-26):ev.kind==='fire'?-32:dy;
        spark(field,x,y,0,color,[
          {transform:'translate('+(sx-x)+'px,'+(sy-y)+'px) scale(.4)'},
          {transform:'translate('+((sx-x)/2)+'px,'+height+'px)',offset:.42},
          {transform:'translate('+dx+'px,'+dy+'px) rotate('+(j*50)+'deg)',opacity:0}
        ],350,20*j,glyph);
      }
    }
    if (hit||miss) {
      spark(field,x-8,y-8,16,color,[
        {transform:'translate('+(sx-x)+'px,'+(sy-y)+'px)'},
        {transform:'translate('+(miss?(x-sx)*.45:0)+'px,'+(miss?-40:0)+'px)',opacity:0}],260);
    }
    if (!miss) for(let i=0;i<14;i++){
      const angle=i*Math.PI/7, rad=34+(i%3)*14;
      spark(field,x,y,5,color,[{opacity:1},{transform:'translate('+Math.cos(angle)*rad+'px,'+Math.sin(angle)*rad+'px)',opacity:0}],320,hit?175:0);
    }
    const value=ev.effect==='rest'?'Recovered':miss?'Miss':heal?'+'+ev.amount:hit?(ev.critical?'Crit! ':'')+'−'+ev.amount:'Switch';
    spark(field,x-25,y,0,color,[{opacity:0},{opacity:1,offset:.2},{transform:'translateY(-44px)',opacity:0}],540,hit?120:0,value);
    if(hit||heal){
      const meter=field.querySelectorAll('.vitals .meter i')[receiver];
      const [hp,max]=field.querySelectorAll('.readout b')[receiver].textContent.split('/').map(Number);
      meter.animate([{width:meter.style.width},{width:100*(hp+(heal?1:-1)*ev.amount)/max+'%'}],{duration:300,delay:150,fill:'forwards'});
    }
    await wait(660);
  }
  window.showArena=async response=>{
    const page=new DOMParser().parseFromString(await response.text(),'text/html');
    const fresh=page.querySelector('main'), marker=page.querySelector('#notice');
    if (!fresh || !marker) {location.href=response.url;return;}
    await effects(page);
    const ending=!!fresh.querySelector('.finish') && !!document.querySelector('.field');
    const previous=[...document.querySelectorAll('.field .sprite')].map(el=>el.dataset.name);
    window.leagueReplace(document.querySelector('main'),fresh);
    sync();
    if(document.body.classList.contains('moving')){
      document.querySelectorAll('.field .sprite').forEach((el,i)=>{
        if(previous[i]!==el.dataset.name) el.querySelector('img')?.animate([
          {opacity:0,scale:'.2',translate:'0 -20px'},{opacity:1,scale:'1.12'}, {scale:'1'}
        ],{duration:360,easing:'ease-out'});
      });
    }
    if (ending) {
      const won=!!document.querySelector('.victory');
      if(prefs.sound) (won?[392,494,587,784]:[330,294,220]).forEach((n,i)=>tone(n,n,.35,i*.13));
      if(prefs.motion && !reduced.matches) document.querySelector('.finish').animate([{opacity:.2,transform:'translateY(14px)'},{opacity:1,transform:'none'}],{duration:360});
    }
  };
})();

// A fresh clock comes from each server-rendered turn. The server validates time and version.
let clockNode, due;
setInterval(()=>{
  const node=document.getElementById('clock');
  if (!node || document.hidden || document.querySelector('main').inert) return;
  const bot=node.dataset.bot==='1';
  if(node!==clockNode){
    clockNode=node;
    due=performance.now()+(bot?1100:Number(node.dataset.remaining)*1000);
  }
  if (!bot && Number(node.dataset.remaining)<0) {node.textContent='Resume';return;}
  const seconds=Math.max(0,Math.ceil((due-performance.now())/1000));
  node.textContent=bot?'AI':seconds+'s';
  node.classList.toggle('urgent',!bot && seconds<=5);
  if(seconds===0){
    due=performance.now()+2000;
    document.getElementById('tick').click();
  }
},150);

// Delegate because each turn replaces the battle markup.
function previewHit(){
  const line=document.querySelector('.predict');
  if(!line) return;
  const move=document.querySelector('.skills button:enabled:hover') ||
             document.querySelector('.skills button:focus-visible');
  const bar=document.querySelector('.rose .vitals .meter');
  if(!bar) return;
  bar.classList.toggle('projected',!!move);
  line.dataset.help ||= line.textContent;
  if(!move){
    line.textContent=line.dataset.help;
    return;
  }
  const hp=Number(move.dataset.after);
  const max=Number(line.dataset.max);
  bar.style.setProperty('--current',bar.querySelector('i').style.width);
  bar.style.setProperty('--remaining',100*hp/max+'%');
  line.textContent=line.dataset.name+' after a normal hit · '+hp+' / '+max+' HP'+
    (hp===0?' · Knockout on hit':'');
}
for(const event of ['pointerover','pointerout','focusin','focusout']){
  document.addEventListener(event,e=>{
    if(e.target.closest('.skills')) requestAnimationFrame(previewHit);
  });
}
