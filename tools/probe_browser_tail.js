// Check the compiled production call macro in Chrome, including indirect hooks.
async (page) => page.evaluate(async () => {
  const legacy = (await import('/_tail-test/wasm_tail_legacy.mjs')).default;
  const optimized = (await import('/_tail-test/wasm_tail_optimized.mjs')).default;
  async function run(factory, n, mode) {
    const lines = [];
    let exit;
    const module = await factory({noInitialRun:true, print:line => lines.push(line),
      printErr:line => lines.push(line), onExit:code => { exit = code; }});
    let error = '';
    try { module.callMain([String(n), String(mode)]); }
    catch (e) { if (e.status !== 0) error = String(e); }
    return {n, mode, exit, lines, error};
  }
  const before = await run(legacy, 200000, 0);
  if (!/Maximum call stack size exceeded/.test(before.error + before.lines.join('\n')))
    throw new Error('Legacy fixture did not reproduce the browser stack limit: ' + JSON.stringify(before));
  const tests = [];
  for (const [n, mode] of [[1000000,0], [1000000,4], [20,1], [20,2]]) {
    const after = await run(optimized, n, mode);
    if (after.error || !after.lines.some(line => line.includes(`tail fixture OK n=${n} mode=${mode}`)))
      throw new Error(JSON.stringify(after));
    tests.push(after);
  }
  return {legacyOverflowReproduced:true, tests};
})
