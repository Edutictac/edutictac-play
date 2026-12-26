// Joc real de cada tipus, idioma, teclat i bancs externs que fallen.
const { test, expect } = require('@playwright/test');

const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAFElEQVR4nGM8ISfHAANMDEgANwcANHYBDK9qubUAAAAASUVORK5CYII=', 'base64');

async function openPlay(page, url = '/play/?lang=es') {
  await page.goto(url);
  await page.locator('html[data-play-ready="true"]').waitFor({ state: 'attached' });
}

async function openActivity(page, request, data, query = '') {
  const response = await request.post('/play/api/activities', { data: { title: 'Prova', question: 'Enunciat visible', language: 'va', ...data } });
  expect(response.status()).toBe(201);
  const { id } = await response.json();
  await page.goto(`/play/${id}${query}`);
  await expect.poll(() => page.frames().length).toBeGreaterThan(1);
  return page.frames().find((frame) => frame !== page.mainFrame());
}

const score = (player) => player.evaluate(() => [H5P.instances[0].getScore(), H5P.instances[0].getMaxScore()]);

async function drop(page, player, text, zone) {
  const card = player.locator('.h5p-draggable').filter({ hasText: text });
  const target = player.locator('.h5p-dropzone').nth(zone);
  await card.scrollIntoViewIfNeeded();
  // Les targetes tornen al seu lloc amb una animació: cal agafar-les quietes.
  await expect.poll(() => player.evaluate(() => H5P.jQuery('.h5p-draggable:animated').length)).toBe(0);
  const from = await card.boundingBox();
  const to = await target.boundingBox();
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 8 });
  await page.mouse.up();
  await expect(card).toHaveClass(/h5p-dropped/);
}

test('clasificar: se ve el enunciado, se puede fallar y se puede acertar', async ({ page, request }) => {
  const player = await openActivity(page, request, {
    type: 'classify', categories: [{ name: 'Mamífers' }, { name: 'Aus' }],
    items: [{ text: 'Gat', category: 0 }, { text: 'Àguila', category: 1 }, { text: 'Gos', category: 0 }],
  });
  await expect(player.getByText('Enunciat visible')).toBeVisible();
  // Sense això, amb ratolí o trackpad la segona targeta es queda penjada en WebKit (iPad).
  await expect(player.locator('.h5p-draggable').first()).toHaveCSS('user-select', 'none');
  await drop(page, player, 'Gat', 1);
  await drop(page, player, 'Àguila', 1);
  await drop(page, player, 'Gos', 0);
  await player.getByRole('button', { name: 'Comprova' }).click();
  await expect.poll(() => score(player)).toEqual([1, 3]);
  await player.getByRole('button', { name: 'Reintenta' }).click();
  await expect(player.locator('.h5p-dropped')).toHaveCount(0);
  for (const [text, zone] of [['Gat', 0], ['Àguila', 1], ['Gos', 0]]) await drop(page, player, text, zone);
  await player.getByRole('button', { name: 'Comprova' }).click();
  await expect.poll(() => score(player)).toEqual([3, 3]);
});

test('ordenar: cada paso empieza en su posición y la actividad se resuelve', async ({ page }) => {
  await openPlay(page, '/play/?lang=va');
  await page.locator('[data-type=ordering]').click();
  await page.locator('#title').fill('Cicle');
  await page.locator('#question').fill('Ordena les fases');
  await page.locator('#addCategory').click();
  await page.locator('#addClassifyItem').click();
  const steps = ['Llavor', 'Planta', 'Flor', 'Fruit'];
  for (let index = 0; index < steps.length; index += 1) {
    await page.locator('.classify-text').nth(index).fill(steps[index]);
    await expect(page.locator('.classify-category').nth(index)).toHaveValue(String(index));
  }
  await page.locator('#save').click();
  await expect.poll(() => page.frames().length).toBeGreaterThan(1);
  const player = page.frames().find((frame) => frame !== page.mainFrame());
  await expect(player.getByText('Ordena les fases')).toBeVisible();
  await expect(player.getByText('Posició 4', { exact: true })).toBeVisible();
  for (let index = 0; index < steps.length; index += 1) await drop(page, player, steps[index], index);
  await player.getByRole('button', { name: 'Comprova' }).click();
  await expect.poll(() => score(player)).toEqual([4, 4]);
});

test('el HTML escrito por el alumnado nunca se ejecuta', async ({ page, request }) => {
  const payload = '<img src=x onerror="top.injectat=1">ab';
  for (const data of [
    { type: 'matching', pairs: [{ left: payload, right: payload }, { left: 'c', right: 'd' }] },
    { type: 'memory', cards: [{ text: payload }, { text: 'b' }] },
    { type: 'classify', categories: [{ name: payload }, { name: 'b' }], items: [{ text: payload, category: 0 }, { text: 'b', category: 1 }, { text: 'c', category: 1 }] },
  ]) {
    const player = await openActivity(page, request, data);
    await expect(player.locator('.h5p-draggable, .h5p-memory-card').first()).toBeVisible();
    await page.waitForTimeout(300);
    expect(await page.evaluate(() => window.injectat)).toBeUndefined();
  }
});

test('la página y el reproductor bloquean el código en línea', async ({ page, request }) => {
  const player = await openActivity(page, request, { type: 'true-false', correct: true });
  await expect(player.getByText('Enunciat visible')).toBeVisible();
  for (const frame of [page.mainFrame(), player]) {
    await frame.evaluate(() => {
      const box = document.createElement('div');
      box.innerHTML = '<img src="data:," onerror="top.injectat=1">';
      document.body.append(box);
      const script = document.createElement('script');
      script.textContent = 'top.injectat=1';
      document.body.append(script);
    });
  }
  await page.waitForTimeout(300);
  expect(await page.evaluate(() => window.injectat)).toBeUndefined();
});

test('en valenciano el reproductor habla valenciano y declara el idioma', async ({ page }) => {
  await openPlay(page, '/play/?lang=va');
  await page.locator('[data-type=dialog-cards]').click();
  await expect(page.locator('.dialog-front').first()).toHaveValue('Capital de França');
  await page.locator('#title').fill('Repàs');
  await page.locator('#question').fill('Estudia');
  await page.locator('#save').click();
  await expect.poll(() => page.frames().length).toBeGreaterThan(1);
  const player = page.frames().find((frame) => frame !== page.mainFrame());
  await expect(player.getByText('Targeta 1 de 3')).toBeVisible();
  await expect(player.locator('html')).toHaveAttribute('lang', 'ca');
  await expect(page.locator('#player iframe')).toHaveAttribute('title', 'Repàs');
});

test('rellenar huecos: muestra el enunciado y acepta apóstrofos', async ({ page, request }) => {
  const player = await openActivity(page, request, { type: 'fill-blanks', text: "Bec *l'aigua*\nde la font" });
  await expect(player.getByText('Enunciat visible')).toBeVisible();
  await player.locator('.h5p-text-input').fill("l'aigua");
  await player.getByRole('button', { name: 'Comprova' }).click();
  await expect.poll(() => score(player)).toEqual([1, 1]);
});

test('sopa de letras y crucigrama aceptan ç, à, ò y ï', async ({ page }) => {
  const words = ['façana', 'plàtan', 'història', 'veïna'];
  await openPlay(page, '/play/?lang=va');
  for (const [type, field] of [['find-words', '.find-word'], ['crossword', '.crossword-answer']]) {
    await page.locator(`[data-type=${type}]`).click();
    await page.locator('#title').fill('Lletres');
    await page.locator('#question').fill('Busca');
    for (let index = 0; index < words.length; index += 1) await page.locator(field).nth(index).fill(words[index]);
    await page.locator('#preview').click();
    await expect(page.locator('#savePreview')).toBeVisible();
    await expect.poll(() => page.frames().length).toBeGreaterThan(1);
    const player = page.frames().find((frame) => frame !== page.mainFrame());
    await expect(player.locator(type === 'crossword' ? '.h5p-crossword-cell' : '.h5p-find-the-words').first()).toBeVisible();
    await page.locator('#edit').click();
    await page.locator('#backHome').click();
  }
});

test('si una palabra del crucigrama no encaja, se dice cuál en lugar de salir en blanco', async ({ page, request }) => {
  const words = ['planeta', 'muntanya', 'bosc', 'riu'].map((answer) => ({ answer, clue: `Pista de ${answer}` }));
  const player = await openActivity(page, request, { type: 'crossword', words });
  await expect(player.getByText(/No s'han pogut col·locar.*bosc/i)).toBeVisible();
});

test('un reto admite saltos finales, cuenta posiciones desde 1 y envía una sola nota', async ({ page }) => {
  const scores = [];
  await page.route('**/play/api/commons/score', async (route) => {
    scores.push(route.request().postDataJSON());
    await route.fulfill({ status: 201, json: { ok: true } });
  });
  await openPlay(page, '/play/?lang=va&assignment_id=tasca-1');
  await page.locator('[data-type=compound]').click();
  await page.locator('#title').fill('Repte');
  await page.locator('#question').fill('Dos passos');
  const [first, second] = [page.locator('.compound-step').nth(0), page.locator('.compound-step').nth(1)];
  await first.locator('.compound-type').selectOption('true-false');
  await first.locator('.compound-title').fill('Aigua');
  await first.locator('.compound-question').fill("L'aigua banya.");
  await second.locator('.compound-title').fill('Vol');
  await second.locator('.compound-question').fill('Qui vola?');
  await second.locator('.compound-answers').fill('*Àguila\nGat\n');
  await page.locator('#addCompoundStep').click();
  const third = page.locator('.compound-step').nth(2);
  await third.locator('.compound-type').selectOption('ordering');
  await third.locator('.compound-title').fill('Ordre');
  await third.locator('.compound-question').fill('Ordena');
  await third.locator('.compound-items').fill('Un | 1\nDos | 2\nTres | 3\n');
  await page.locator('#save').click();
  await expect(page.locator('#download')).toBeVisible();
  const id = new URL(page.url()).pathname.split('/').pop();
  const saved = await (await page.request.get(`/play/api/activities/${id}`)).json();
  expect(saved.activities[2].items.map((item) => item.category)).toEqual([0, 1, 2]);
  await expect.poll(() => page.frames().length).toBeGreaterThan(1);
  const player = page.frames().find((frame) => frame !== page.mainFrame());
  await player.getByRole('radio', { name: 'Verdader' }).click();
  await player.getByRole('button', { name: /^Comprova/ }).first().click();
  await player.locator('.h5p-question-next:visible').click();
  await player.getByRole('radio', { name: 'Gat' }).click();
  await player.locator('.h5p-question-check-answer:visible').click();
  await player.locator('.h5p-question-next:visible').click();
  await expect(player.locator('.h5p-draggable:visible')).toHaveCount(3);
  await expect(player.getByRole('button', { name: 'Pantalla completa' })).toBeVisible();
  expect(scores).toHaveLength(0);
  for (const [index, text] of ['Un', 'Dos', 'Tres'].entries()) await drop(page, player, text, index);
  await player.locator('.h5p-question-check-answer:visible').click();
  await player.locator('.h5p-question-finish:visible').click({ timeout: 8000 });
  await expect.poll(() => scores.length).toBe(1);
  expect(scores[0].metadata).toMatchObject({ verb: 'completed', raw_score: 4, max_score: 5 });
});

test('un enlace caducado se explica en el idioma elegido', async ({ page }) => {
  await openPlay(page, '/play/0000dead?lang=va');
  await expect(page.getByRole('alert').filter({ hasText: 'ha caducat' })).toBeVisible();
  await expect(page.locator('#home')).toBeVisible();
});

test('clasificar no deja añadir más de cuatro categorías', async ({ page }) => {
  await openPlay(page);
  await page.locator('[data-type=classify]').click();
  await page.locator('#addCategory').click();
  await page.locator('#addCategory').click();
  await expect(page.locator('.category-name')).toHaveCount(4);
  await expect(page.locator('#addCategory')).toBeDisabled();
  // La categoria triada s'ha de poder llegir també en el mòbil.
  const width = await page.locator('.classify-category').first().evaluate((select) => select.getBoundingClientRect().width);
  expect(width).toBeGreaterThanOrEqual(120);
});

test('teclado: el foco llega a la pantalla nueva y a la subida de archivos', async ({ page }) => {
  await openPlay(page);
  await page.locator('[data-type=memory]').focus();
  await page.keyboard.press('Enter');
  await expect(page.locator('#editorTitle')).toBeFocused();
  await expect(page).toHaveTitle(/Memory · EduTicTac Play/);
  await page.locator('.card-text').first().focus();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Imagen: Subir archivo').first()).toBeFocused();
  await page.locator('input[type=file]').nth(1).setInputFiles({ name: 'so.txt', mimeType: 'text/plain', buffer: Buffer.from('x') });
  await expect(page.locator('#formError')).toContainText('OGG, MP3 o WAV');
});

function bankItem(provider, title) {
  return { provider, id: 1, title, credit: `${provider} · CC0`, thumbnail_url: `/play/api/banks/${provider}/1/thumbnail`, content_url: `/play/api/banks/${provider}/1/content` };
}

async function openBanks(page, { rebost = false } = {}) {
  await page.route('**/play/api/config', (route) => route.fulfill({ json: { rebost, banks: true, commonsBase: null } }));
  await page.route('**/play/api/banks', (route) => route.fulfill({ json: { providers: [{ id: 'arasaac', name: 'ARASAAC' }, { id: 'openverse', name: 'Openverse' }] } }));
  await page.route('**/play/api/banks/*/1/*', (route) => route.fulfill({ contentType: 'image/png', body: PNG }));
  await openPlay(page);
  await page.locator('[data-type=memory]').click();
}

test('los bancos externos funcionan sin Rebost y un banco lento no pisa al siguiente', async ({ page }) => {
  let release;
  const slow = new Promise((resolve) => { release = resolve; });
  await openBanks(page);
  await page.route('**/play/api/banks/arasaac/search?*', async (route) => {
    await slow;
    await route.fulfill({ json: { items: [bankItem('arasaac', 'Lenta')] } }).catch(() => {});
  });
  await page.route('**/play/api/banks/openverse/search?*', (route) => route.fulfill({ json: { items: [bankItem('openverse', 'Rápida')] } }));
  await page.locator('.memory-row').first().getByRole('button', { name: 'Bancos externos' }).click();
  const dialog = page.locator('.rebost-dialog');
  await dialog.locator('input[type=search]').fill('casa');
  await dialog.getByRole('button', { name: 'Buscar' }).click();
  await expect(dialog.getByRole('status')).toHaveText('Cargando…');
  await dialog.locator('select').selectOption('openverse');
  await expect(dialog.locator('.rebost-card')).toContainText('Rápida');
  release();
  await page.waitForTimeout(200);
  await expect(dialog.locator('.rebost-card')).toHaveCount(1);
  await dialog.getByRole('button', { name: 'Elegir: Rápida' }).click();
  await expect(page.locator('.memory-row').first().locator('.editor-thumbnail')).toBeVisible();
});

test('si un banco no responde se avisa, se puede reintentar y el formulario sigue ahí', async ({ page }) => {
  let calls = 0;
  await page.clock.install();
  await openBanks(page);
  await page.route('**/play/api/banks/arasaac/search?*', async (route) => {
    calls += 1;
    if (calls === 1) return; // mai contesta
    if (calls === 2) return route.fulfill({ status: 502, json: { error: 'bank_unavailable' } });
    if (calls === 3) return route.fulfill({ status: 429, json: { error: 'bank_rate_limited' } });
    return route.fulfill({ json: { items: [bankItem('arasaac', 'Casa')] } });
  });
  await page.locator('.card-text').first().fill('Casa');
  await page.locator('.memory-row').first().getByRole('button', { name: 'Bancos externos' }).click();
  const dialog = page.locator('.rebost-dialog');
  await dialog.locator('input[type=search]').fill('casa');
  await dialog.getByRole('button', { name: 'Buscar' }).click();
  await expect.poll(() => calls).toBe(1);
  await page.clock.runFor(21000);
  await expect(dialog.getByRole('alert')).toContainText('tarda demasiado');
  await dialog.getByRole('button', { name: 'Reintentar' }).click();
  await expect(dialog.getByRole('alert')).toContainText('No se ha podido consultar');
  await dialog.getByRole('button', { name: 'Reintentar' }).click();
  await expect(dialog.getByRole('alert')).toContainText('Demasiadas búsquedas');
  await dialog.getByRole('button', { name: 'Reintentar' }).click();
  await expect(dialog.locator('.rebost-card')).toHaveCount(1);
  await page.keyboard.press('Escape');
  await expect(page.locator('.card-text').first()).toHaveValue('Casa');
});
