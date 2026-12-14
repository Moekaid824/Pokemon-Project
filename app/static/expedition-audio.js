// Original synthesized loops. Keep one context alive while turns replace the form.
(() => {
  const Audio=window.AudioContext || window.webkitAudioContext;
  const on={music:true,sound:true};
  let ctx, master, music, effects, scene='', step=0, timer;
  function readPreferences(){
    for(const key in on){
      try { on[key]=localStorage.getItem('league-'+key)!=='false'; } catch {}
    }
  }
  function hint(){
    const help=document.querySelector('[data-resume]');
    if(help) help.hidden=!Audio || !on.music || ctx?.state==='running';
  }
  function unlock(){
    if(!Audio || document.hidden || (!on.sound && !on.music)) return;
    try {
      if(!ctx || ctx.state==='closed'){
        ctx=new Audio();
        master=ctx.createGain();
        music=ctx.createGain();
        effects=ctx.createGain();
        music.gain.value=Number(on.music);
        effects.gain.value=Number(on.sound);
        music.connect(master);
        effects.connect(master);
        master.connect(ctx.destination);
        ctx.onstatechange=hint;
      }
      master.gain.setTargetAtTime(1,ctx.currentTime,.03);
      if(ctx.state!=='running') ctx.resume().then(hint,hint);
    }catch{}
    hint();
  }
  function note(bus,hz,end,length,delay=0,wave='sine',level=.045){
    if(!bus || document.hidden) return;
    const osc=ctx.createOscillator(), volume=ctx.createGain(), start=ctx.currentTime+delay;
    osc.type=wave;
    osc.frequency.setValueAtTime(hz,start);
    osc.frequency.exponentialRampToValueAtTime(end,start+length);
    volume.gain.setValueAtTime(.0001,start);
    volume.gain.exponentialRampToValueAtTime(level,start+.012);
    volume.gain.exponentialRampToValueAtTime(.0001,start+length);
    osc.connect(volume).connect(bus);
    osc.start(start); osc.stop(start+length+.015);
  }
  const motifs=[
    [0,7,12,16,14,7,9,4], [0,12,7,15,14,10,7,3],
    [0,4,7,12,16,19,14,12], [0,3,7,10,12,7,6,3]
  ];
  const roots=[[130.81,110,87.31,98],[110,87.31,130.81,98],
               [146.83,110,123.47,98],[98,98,73.42,87.31]];
  // A slower, unhurried melody for the map. The battle pulse starts on entry.
  const mapNotes=[0,7,12,16,14,7,4,9, 0,7,11,14,12,7,4,2];
  function tick(){
    timer=setTimeout(tick,scene==='map'?310:190);
    if(!scene || !on.music || document.hidden || ctx?.state!=='running') return;
    if(scene==='map'){
      const root=[130.81,110,87.31,98][Math.floor(step/8)];
      const pitch=root*2**(1+mapNotes[step%16]/12);
      if(step%4===0){
        note(music,root,root,1.54,0,'triangle',.043);
        note(music,root*1.5,root*1.5,1.34,.06,'sine',.021);
      }
      if(step%8!==7) note(music,pitch,pitch,.86,0,'sine',.033);
      step=(step+1)%32;
      return;
    }
    const n=Number(scene), base=roots[n][Math.floor(step/8)%4];
    const pitch=base*2**(1+motifs[n][step%8]/12);
    if(step%4===0) note(music,base,base,.62,0,'triangle',.056);
    if(step%8!==7) note(music,pitch,pitch,.31,0,'sine',.028);
    if(n===3 && step%2===0) note(music,135,42,.13,0,'triangle',.055);
    step=(step+1)%32;
  }
  function changeScene(next){
    if(scene===next) return;
    const previous=scene;
    scene=next;
    step=0;
    clearTimeout(timer);
    if(music && previous){
      const old=music, now=ctx.currentTime;
      old.gain.cancelScheduledValues(now);
      old.gain.setTargetAtTime(0,now,.12);
      setTimeout(()=>old.disconnect(),750);
      music=ctx.createGain();
      music.connect(master);
      music.gain.setValueAtTime(0,now);
      music.gain.linearRampToValueAtTime(Number(on.music),now+.48);
    }
    tick();
    if(previous && next!=='map') chime([330,494,659]);
  }
  function chime(notes){
    if(on.sound) notes.forEach((hz,i)=>note(effects,hz,hz,.28,i*.095,'triangle',.075));
  }
  function action(key,effect){
    if(!on.sound || key==='leave') return;
    if(key.startsWith('swap-')) return chime([440,660,880]);
    if(key==='salve') return chime([440,554,659]);
    if(key==='catch') return chime([392,523,659]);
    if(effect==='miss') return note(effects,780,240,.17);
    note(effects,key==='burst'?820:560,115,.16);
    note(effects,165,48,.21,.1,'triangle',.13);
  }
  function sync(form,outcome,turn=false){
    for(const b of form.querySelectorAll('[data-audio]')){
      const k=b.dataset.audio;
      b.disabled=!Audio;
      b.setAttribute('aria-pressed',String(!!Audio && on[k]));
      b.textContent=(k==='music'?'Music':'Sound')+(!Audio?' unavailable':on[k]?' on':' off');
    }
    const field=form.querySelector('.wild');
    const next=field?(field.dataset.boss==='1'?'3':form.dataset.region):'map';
    changeScene(next);
    hint();
    if(turn && field && on.sound && field.dataset.reply==='hit'){
      note(effects,210,65,.18,0,'triangle',.09);
    }
    if(outcome) chime({caught:[523,659,784,1047],won:[392,494,587,784],lost:[392,330,247,196]}[outcome]);
  }
  function apply(){
    unlock();
    if(ctx && music){
      music.gain.cancelScheduledValues(ctx.currentTime);
      music.gain.setTargetAtTime(Number(on.music),ctx.currentTime,.02);
      effects.gain.setTargetAtTime(Number(on.sound),ctx.currentTime,.01);
    }
    sync(document.querySelector('.trail'));
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('[data-audio]');
    if(!b){ if(ctx?.state!=='running') unlock(); return; }
    const key=b.dataset.audio;
    on[key]=!on[key];
    try {localStorage.setItem('league-'+key,String(on[key]));} catch {}
    apply();
    if(key==='sound' && on.sound) chime([523,784]);
  });
  // A fresh navigation can need a new user gesture. Retry without changing mute settings.
  function gesture(){ if(ctx?.state!=='running') unlock(); }
  for(const event of ['pointerdown','keydown','touchend']) document.addEventListener(event,gesture,{passive:true});
  function restore(){
    if(document.hidden) return;
    readPreferences();
    apply();
  }
  function quiet(){
    if(master) master.gain.setTargetAtTime(0,ctx.currentTime,.012);
  }
  // Silence the bus and skip notes in hidden tabs. No asynchronous suspend/resume race.
  document.addEventListener('visibilitychange',()=>document.hidden?quiet():restore());
  window.addEventListener('pagehide',quiet);
  window.addEventListener('pageshow',restore);
  window.addEventListener('focus',restore);
  window.addEventListener('storage',e=>{
    if(e.key==='league-sound' || e.key==='league-music') restore();
  });
  window.trailAudio={unlock,sync,action};
  readPreferences();
  apply();
})();
