(() => {
  const search = document.getElementById('icon-search');
  const output = document.getElementById('icon-count');
  const options = [...document.querySelectorAll('.portrait-picker label')];
  const normalize = s => s.toLowerCase().replace(/[-\s]/g, '');
  function refresh() {
    let count = 0;
    const query = normalize(search.value);
    for (const option of options) {
      option.hidden = !normalize(option.querySelector('span').textContent).includes(query);
      if (!option.hidden) count++;
    }
    const selected = document.querySelector('.portrait-picker input:checked');
    const name = selected?.closest('label').querySelector('span').textContent;
    output.textContent = (count ? count + ' of ' + options.length : 'No matches') +
      (name ? ' · Selected ' + name : '');
  }
  search.hidden = false;
  search.addEventListener('input', refresh);
  search.addEventListener('keydown', e => {
    if (e.key === 'Enter') e.preventDefault();
  });
  search.closest('fieldset').addEventListener('change', refresh);
  refresh();
})();
