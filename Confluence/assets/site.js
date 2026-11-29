// Page-local filtering works with file:// and needs no server or external libraries.
for (const input of document.querySelectorAll('[data-filter]')) {
  const container = document.getElementById(input.dataset.filter);
  if (!container) continue;
  input.addEventListener('input', () => {
    const query = input.value.toLocaleLowerCase('ru').trim();
    let visible = 0;
    for (const card of container.querySelectorAll('[data-card]')) {
      const match = card.textContent.toLocaleLowerCase('ru').includes(query);
      card.classList.toggle('hidden', !match);
      if (match) visible++;
    }
    const status = document.getElementById(input.dataset.filter + '-status');
    if (status) status.textContent = visible ? '' : 'По этому запросу страниц не найдено.';
  });
}
