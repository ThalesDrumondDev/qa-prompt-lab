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
  '100.69.138.116',
  'servidorthales.taila61105.ts.net',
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

/**
 * Serve static files from /browser
 */
app.use(
  express.static(browserDistFolder, {
    maxAge: '1y',
    index: false,
    redirect: false,
  }),
);

/**
 * Handle all other requests by rendering the Angular application,
 * falling back to index.html if SSR rejects the host with 400.
 */
app.use((req, res, next) => {
  angularApp
    .handle(req)
    .then((response) => {
      if (!response) {
        next();
        return;
      }

      if (response.status === 400) {
        res.status(200).sendFile(join(browserDistFolder, 'index.html'));
        return;
      }

      return writeResponseToNodeResponse(response, res);
    })
    .catch(() => {
      res.status(200).sendFile(join(browserDistFolder, 'index.html'));
    });
});

/**
 * Start the server if this module is the main entry point, or it is ran via PM2.
 * The server listens on the port defined by the `PORT` environment variable, or defaults to 4000.
 */
if (isMainModule(import.meta.url) || process.env['pm_id']) {
  const port = process.env['PORT'] || 4000;
  app.listen(port, (error) => {
    if (error) {
      throw error;
    }

    console.log(`Node Express server listening on http://localhost:${port}`);
  });
}

/**
 * Request handler used by the Angular CLI (for dev-server and during build) or Firebase Cloud Functions.
 */
export const reqHandler = createNodeRequestHandler(app);