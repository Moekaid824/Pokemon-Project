(() => {
  const get = id => document.getElementById(id);
  const frames = JSON.parse(get('frames').textContent);
  const seek = get('seek'), play = get('play'), last = frames.length - 1;
  let timer;
  function pause() {
    clearInterval(timer);
    timer = null;
    play.textContent = 'Play';
  }
  function draw(index) {
    seek.value = index;
    get('prev').disabled = index === 0;
    get('next').disabled = index === last;
    if (index === last) pause();
    const frame = frames[index];
    get('caption').textContent = index + ' / ' + last + ' · ' + frame.text;
    document.querySelectorAll('.lineup').forEach(panel => {
      const side = panel.dataset.side;
      panel.textContent = frame.potions[side] + ' potions';
      frame.teams[side].forEach(([name,hp,max,status,guard],i) => {
        const line = document.createElement('p');
        line.textContent = [i ? name : '★ '+name, hp+'/'+max, status, guard && 'Guard'].filter(Boolean).join(' · ');
        const bar = document.createElement('progress');
        bar.max = max;
        bar.value = hp;
        bar.setAttribute('aria-label',name+' HP');
        panel.append(line,bar);
      });
    });
  }
  seek.oninput = () => { pause(); draw(+seek.value); };
  get('prev').onclick = () => { pause(); draw(+seek.value-1); };
  get('next').onclick = () => { pause(); draw(+seek.value+1); };
  play.onclick = () => {
    if (timer) return pause();
    if (+seek.value === last) draw(0);
    timer = setInterval(() => draw(+seek.value+1),1500);
  };
  draw(0);
})();
