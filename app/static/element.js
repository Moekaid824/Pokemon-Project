// One short-lived effects layer shared by wild encounters and the arena.
(() => {
  const hues={fire:20,water:195,grass:128,electric:50,ice:176,psychic:322,ghost:267,
    poison:286,steel:207,fairy:341,dragon:252,ground:32,rock:40,fighting:7,
    bug:80,dark:238,flying:187};
  window.elementArc=(field,kind,source,target,duration)=>{
    if(!field || !document.body.classList.contains('moving') ||
       matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const nodes=field.matches('.wild')?field.querySelectorAll(':scope > div'):field.querySelectorAll('.sprite');
    const r=field.getBoundingClientRect();
    const center=node=>{
      const b=(node.querySelector('img:not([hidden])')||node).getBoundingClientRect();
      return [b.left+b.width/2-r.left,b.top+b.height/2-r.top];
    };
    const [x,y]=center(nodes[source]),[tx,ty]=center(nodes[target]);
    const layer=document.createElement('canvas');
    layer.width=r.width; layer.height=r.height;
    layer.style.cssText='position:absolute;inset:0;width:100%;height:100%;z-index:7;pointer-events:none';
    layer.setAttribute('aria-hidden','true');
    field.append(layer);
    const g=layer.getContext('2d'), start=performance.now();
    const hue=hues[kind];
    const color=hue===undefined?'#fff':('hsl('+hue+' 100% 69%)');
    g.shadowColor=color;g.shadowBlur=10;g.lineCap='round';
    function render(now){
      const t=Math.max(0,(now-start)/duration);
      if(!field.isConnected || t>=1){layer.remove();return;}
      g.clearRect(0,0,r.width,r.height);
      g.globalAlpha=Math.min(1,(1-t)*3);
      g.strokeStyle=color;g.fillStyle=color;
      const u=Math.min(1,t*1.55),dx=tx-x,dy=ty-y;
      if(kind==='electric'){
        g.beginPath();g.moveTo(x,y);
        for(let j=1;j<=16;j++){
          const a=j*u/16;
          g.lineTo(x+a*dx,y+a*dy+(j===16?0:Math.sin(j*13.6+t*16)*16));
        }
        g.lineWidth=5;g.stroke();g.strokeStyle='white';g.lineWidth=1.7;g.stroke();
      }else{
        for(let j=0;j<15;j++){
          const a=Math.max(0,u-j*.031), wave=Math.sin(a*Math.PI);
          const bend=kind==='water'?25*Math.sin(a*12):kind==='fire'?-j*2:
            ['ghost','psychic','poison','fairy'].includes(kind)?30*Math.cos(j*1.2+t*13):-25;
          g.save();
          g.translate(x+dx*a,y+dy*a+wave*bend);
          g.rotate(a*9+j);
          const size=10-j*.55;
          g.fillStyle=j%4===0?'#fff':color;
          g.beginPath();
          if(['grass','ice','rock','steel','bug'].includes(kind)){
            g.moveTo(0,-size*1.6);g.lineTo(size,0);g.lineTo(0,size*1.6);g.lineTo(-size,0);
          }else g.arc(0,0,size,0,2*Math.PI);
          g.fill();g.restore();
        }
      }
      if(t>.55){
        g.strokeStyle=color;g.lineWidth=3;
        g.beginPath();g.arc(tx,ty,100*(t-.55),0,Math.PI*2);g.stroke();
      }
      requestAnimationFrame(render);
    }
    requestAnimationFrame(render);
  };
})();
