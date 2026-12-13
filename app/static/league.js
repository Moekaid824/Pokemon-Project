// Apply the battle motion preference to the lineup and portraits too.
if (!document.querySelector('[src*="arena.js"]')) {
  let motion=true;
  try { motion=localStorage.getItem('league-motion')!=='false'; } catch {}
  document.body.classList.toggle('moving',motion);
}
// Dragging uses the keyboard-accessible Move form and its normal validation.
const lineup=[...document.querySelectorAll('.cards .card')];
let source;
for (const [position,card] of lineup.entries()){
  const grip=card.querySelector('.portrait');
  grip.draggable=true;
  grip.title='Drag to another slot or use Move below';
  grip.ondragstart=e=>{
    source=card;
    e.dataTransfer.setData('text/plain',String(position));
  };
  card.ondragover=e=>{
    if(source && source!==card){
      e.preventDefault();
      card.classList.add('dragover');
    }
  };
  card.ondragleave=()=>card.classList.remove('dragover');
  card.ondrop=e=>{
    if(!source || source===card) return;
    e.preventDefault();
    const form=source.querySelector('.order');
    form.querySelector('select').value=position;
    form.requestSubmit();
  };
  grip.ondragend=()=>{
    source=null;
    lineup.forEach(item=>item.classList.remove('dragover'));
  };
}
