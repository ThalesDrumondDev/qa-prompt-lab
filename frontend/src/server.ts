import {
  AngularNodeAppEngine,
  createNodeRequestHandler,
  isMainModule,
  writeResponseToNodeResponse,
} from '@angular/ssr/node';
import express from 'express';
import { join } from 'node:path';

const browserDistFolder = join(import.meta.dirname, '../browser');

const allowedHosts = new Set([
  'localhost',
  '127.0.0.1',
  '192.168.1.191',
]);

const app = express();
const angularApp = new AngularNodeAppEngine();

app.use((req, res, next) => {
  const hostHeader = (req.headers['x-forwarded-host'] || req.headers.host || '')
    .toString()
    .split(',')[0]
    .trim()
    .replace(/:\d+$/, '');

  if (hostHeader && !allowedHosts.has(hostHeader)) {
    res.status(403).send('Forbidden host');
    return;
  }

  delete req.headers['x-forwarded-host'];
  req.headers.host = `localhost:${process.env['PORT'] || 4000}`;
  next();
});

app.use(
  express.static(browserDistFolder, {
    maxAge: '1y',
    index: false,
    redirect: false,
  }),
);

app.use((req, res, next) => {
  angularApp
    .handle(req)
    .then((response) =>
      response ? writeResponseToNodeResponse(response, res) : next(),
    )
    .catch(() => res.sendFile(join(browserDistFolder, 'index.html')));
});

if (isMainModule(import.meta.url) || process.env['pm_id']) {
  const port = process.env['PORT'] || 4000;
  app.listen(port, (error) => {
    if (error) {
      throw error;
    }

    console.log(`Node Express server listening on http://localhost:${port}`);
  });
}

export const reqHandler = createNodeRequestHandler(app);