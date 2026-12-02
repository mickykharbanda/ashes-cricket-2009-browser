#!/usr/bin/env python3
"""Loopback-only mobile runtime/real-WebKit probe; never part of the website."""
import argparse
import functools
import importlib.util
import json
from pathlib import Path
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path.home() / '.cache/ashes-browser'
spec = importlib.util.spec_from_file_location('game_server', ROOT.parent / 'game-room-public/tools/serve_local.py')
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

PROBE = '''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
<title>iOS engine check</title><style>body{background:#07140c;color:#eaffef;font:16px system-ui;padding:24px}</style>
<h1>iOS engine check</h1><pre id="result">Checking engine compatibility…</pre>
<script src="/__ios_compile/split-loader.js"></script><script>
(async()=>{
 const proof={userAgent:navigator.userAgent,isolated:crossOriginIsolated,hasWebGPU:!!navigator.gpu};
 const start=performance.now();
 try{
  const main=await WebAssembly.compileStreaming(fetch('/__ios_compile/primary.wasm'));
  proof.primaryCompiled=true;proof.primaryMs=performance.now()-start;
  for(const file of ['code000.wasm','code037.wasm','code075.wasm'])
    await WebAssembly.compileStreaming(fetch('/__ios_compile/'+file));
  proof.codeSamplesCompiled=3;
  const state=RecompSplitLoader.install({base:location.origin+'/__ios_fixture/'});
  const memory=new WebAssembly.Memory({initial:1,maximum:2,shared:true});
  const {instance}=await WebAssembly.instantiateStreaming(fetch('/__ios_fixture/primary.wasm'),{env:{memory}});
  proof.result=instance.exports.run(40);proof.sharedValue=new Uint32Array(memory.buffer)[0];
  proof.coldModules=state.modules.size;proof.pass=proof.result===42&&proof.sharedValue===2&&state.modules.size===2;
 }catch(error){proof.error=String(error);proof.stack=error.stack;proof.pass=false;}
 proof.elapsedMs=performance.now()-start;
 document.getElementById('result').textContent=JSON.stringify(proof,null,2);
 await fetch('/__ios_report/compile',{method:'POST',body:JSON.stringify(proof)});
})();</script>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--port', type=int, default=8819)
    args = parser.parse_args()

    class Handler(server.Handler):
        def translate_path(self, path):
            url = urllib.parse.urlparse(path).path
            if url.startswith('/__ios_compile/'):
                name = Path(url).name
                if name == 'primary.wasm':
                    return str(args.runtime / 'Ashes2009Mobile.wasm')
                if name == 'split-loader.js':
                    return str(ROOT / 'kit/web/player/split-loader.js')
                if name.startswith('code') and name.endswith('.wasm'):
                    return str(args.runtime / 'code' / name)
            if url.startswith('/__ios_fixture/'):
                return str(args.fixture / Path(url).name)
            return super().translate_path(path)

        def html(self, value):
            data = value.encode()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == '/__ios_probe':
                return self.html(PROBE)
            if parsed.path.endswith('/mobile.html') and '__autotest' in urllib.parse.parse_qs(parsed.query):
                value = Path(self.translate_path(parsed.path)).read_text()
                value = value.replace('</body>', '''<script>
document.getElementById('mobile-start').click();
let tries=0;const timer=setInterval(async()=>{
 const message=document.getElementById('mobile-message')?.textContent;
 if(!message&&++tries<30)return;
 clearInterval(timer);
 const proof={userAgent:navigator.userAgent,isolated:crossOriginIsolated,
  message,status:document.getElementById('status')?.textContent,frames:frames.length,
  canvas:!!document.querySelector('canvas'),gpu:!!navigator.gpu};
 await fetch('/__ios_report/game',{method:'POST',body:JSON.stringify(proof)});
},1000);</script></body>''')
                return self.html(value)
            return super().do_GET()

        def do_POST(self):
            if not self.path.startswith('/__ios_report/'):
                self.send_error(404)
                return
            length = min(int(self.headers.get('Content-Length', '0')), 65536)
            proof = json.loads(self.rfile.read(length))
            name = 'ios-webkit-' + Path(self.path).name + '-proof.json'
            (CACHE / name).write_text(json.dumps(proof, indent=2) + '\n')
            print('RECEIVED', name, json.dumps(proof), flush=True)
            self.send_response(204)
            self.end_headers()

    handler = functools.partial(Handler, directory=str(args.site))
    with server.Server(('127.0.0.1', args.port), handler) as instance:
        print('Loopback mobile test server:', args.port, flush=True)
        instance.serve_forever()


if __name__ == '__main__':
    main()
