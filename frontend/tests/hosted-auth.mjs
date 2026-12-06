import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { createServer } from 'node:net';

const password = randomBytes(24).toString('hex');
const socket=createServer();
await new Promise(resolve=>socket.listen(0,'127.0.0.1',resolve));
const port=socket.address().port;
await new Promise(resolve=>socket.close(resolve));
const base=`http://127.0.0.1:${port}`;
const server = spawn(process.execPath, ['node_modules/next/dist/bin/next', 'start', '--hostname', '127.0.0.1', '--port', String(port)], {
  env: {...process.env, HOSTED_MODE:'true', PULSE_AUTH_USERNAME:'test-user', PULSE_AUTH_PASSWORD:password}, stdio:'ignore',
});
try {
  let ready=false;
  for (let attempt=0;attempt<60;attempt++) {
    try { const r=await fetch(base); if(r.status===401){ready=true;break;} } catch {}
    await new Promise(resolve=>setTimeout(resolve,200));
  }
  assert(ready,'El servidor debe negar acceso sin autenticación');
  const headers = {authorization:'Basic '+Buffer.from('test-user:'+password).toString('base64')};
  assert.equal((await fetch(base,{headers})).status,200);
  assert.equal((await fetch(base+'/api/session')).status,401);
  assert.equal((await fetch(base,{headers:{authorization:'Basic '+Buffer.from('test-user:wrong').toString('base64')}})).status,401);
  console.log('Autenticación alojada: HTML y API protegidos; acceso correcto aprobado, acceso incorrecto rechazado.');
} finally {
  server.kill();
}
