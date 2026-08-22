const http = require('http');
const fs = require('fs');
const path = require('path');
const { exec } = require('child_process');

const PORT = process.env.PORT || 8080;
const PROJECT_ROOT = path.resolve(__dirname, '..');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.ttf': 'font/ttf'
};

const server = http.createServer((req, res) => {
  let reqUrl = decodeURI(req.url.split('?')[0]);

  // Root redirect to UI
  if (reqUrl === '/' || reqUrl === '/ui' || reqUrl === '/ui/') {
    reqUrl = '/src/linos_shell/ui/index.html';
  }

  let filePath = path.join(PROJECT_ROOT, reqUrl);

  // Security check: ensure path is inside PROJECT_ROOT
  if (!filePath.startsWith(PROJECT_ROOT)) {
    res.writeHead(403);
    res.end('Forbidden');
    return;
  }

  fs.stat(filePath, (err, stats) => {
    if (err || !stats.isFile()) {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end(`404 Not Found: ${reqUrl}`);
      return;
    }

    const ext = path.extname(filePath).toLowerCase();
    const contentType = MIME_TYPES[ext] || 'application/octet-stream';

    res.writeHead(200, {
      'Content-Type': contentType,
      'Cache-Control': 'no-cache'
    });

    const stream = fs.createReadStream(filePath);
    stream.pipe(res);
  });
});

function startServer(port) {
  server.listen(port, '127.0.0.1', () => {
    const url = `http://localhost:${port}/src/linos_shell/ui/index.html`;
    console.log('='.repeat(65));
    console.log('  🚀 LinOS Desktop UI Önizleme Sunucusu Başlatıldı');
    console.log('='.repeat(65));
    console.log(`  🌐 URL: ${url}`);
    console.log('  ⌨️  Kapatmak için CTRL+C tuşlarına basabilirsiniz.');
    console.log('='.repeat(65));

    // Open default browser automatically
    const startCmd = process.platform === 'win32' ? `start "" "${url}"` :
                     process.platform === 'darwin' ? `open "${url}"` :
                     `xdg-open "${url}"`;
    exec(startCmd);
  });
}

let currentPort = PORT;
server.on('error', (err) => {
  if (err.code === 'EADDRINUSE') {
    currentPort += 1;
    console.log(`[!] Port ${currentPort - 1} meşgul, alternatif port ${currentPort} deneniyor...`);
    startServer(currentPort);
  } else {
    console.error('Sunucu hatası:', err);
  }
});

startServer(currentPort);
