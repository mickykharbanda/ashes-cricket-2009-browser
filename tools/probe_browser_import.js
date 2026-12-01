// Exercise the real import worker in a dedicated test folder, without launching
// the game or changing the player's saves. Run via Playwright CLI run-code.
async (page) => page.evaluate(async () => {
  const game = (await fetch('/games.json').then(r => r.json())).find(g => g.id === 'ashes2009');
  if (!game) throw new Error('Local Ashes manifest is missing');
  const probe = {...game, id:'ashes2009-import-probe-' + Date.now()};
  const manifestUrl = new URL('/ashes2009/assets.json', location.href).href;
  const results = [];
  for (let round = 0; round < 2; ++round) {
    const worker = new Worker('/worker.js', {type:'module'});
    try {
      const result = await new Promise((resolve, reject) => {
        worker.onmessage = ({data}) => {
          if (data.progress) return;
          if (data.error) reject(new Error(data.error));
          else resolve(data.result);
        };
        worker.onerror = event => reject(new Error(event.message));
        worker.postMessage({id:1, cmd:'streamSetup', game:probe, manifestUrl});
      });
      if (result.result !== 'done') throw new Error(JSON.stringify(result));
      results.push({round:round ? 'cached' : 'fresh', ...result});
    } finally { worker.terminate(); }
  }
  return {testFolder:probe.id, results};
})
