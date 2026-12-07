import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

const frontendRoot = path.dirname(fileURLToPath(import.meta.url));
const staticRoot = path.resolve(frontendRoot, "../backend/static");

const DJANGO_ORIGIN = "http://127.0.0.1:8000";

function proxySiteRoot(): Plugin {
  return {
    name: "proxy-site-root",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const url = req.url ?? "";
        if (!(url === "/" || url.startsWith("/?"))) {
          next();
          return;
        }
        const proxied = http.request(
          {
            hostname: "127.0.0.1",
            port: 8000,
            path: url,
            method: req.method,
            headers: { ...req.headers, host: "127.0.0.1:8000" },
          },
          (upstream) => {
            res.writeHead(upstream.statusCode ?? 502, upstream.headers);
            upstream.pipe(res);
          },
        );
        proxied.on("error", () => {
          if (!res.headersSent) {
            res.statusCode = 502;
          }
          res.end();
        });
        req.pipe(proxied);
      });
    },
  };
}

export default defineConfig({
  base: "/app/",
  plugins: [react(), proxySiteRoot()],
  server: {
    port: 5173,
    fs: {
      // Shared fonts live in backend/static, outside this package.
      allow: [frontendRoot, staticRoot],
    },
    proxy: {
      "/healthz": DJANGO_ORIGIN,
      "/api": DJANGO_ORIGIN,
      "/legal": DJANGO_ORIGIN,
      "/robots.txt": DJANGO_ORIGIN,
      "/sitemap.xml": DJANGO_ORIGIN,
      "/static": DJANGO_ORIGIN,
      "/help": DJANGO_ORIGIN,
      "/r": DJANGO_ORIGIN,
      "/s": DJANGO_ORIGIN,
      "/p": DJANGO_ORIGIN,
      "/e": DJANGO_ORIGIN,
      "/status": DJANGO_ORIGIN,
      "/report": DJANGO_ORIGIN,
      "/n": DJANGO_ORIGIN,
    },
  },
  build: {
    modulePreload: {
      resolveDependencies(_filename, deps) {
        return deps.filter((dep) => !dep.includes("engine-"));
      },
    },
    rollupOptions: {
      output: {
        manualChunks(id) {
          const normalized = id.split("\\").join("/");
          if (
            normalized.includes("commonjsHelpers") ||
            normalized.includes("preload-helper")
          ) {
            return "runtime";
          }
          if (normalized.includes("/node_modules/three/")) {
            return "engine-three";
          }
          if (
            normalized.includes("/node_modules/pixi.js/") ||
            normalized.includes("/node_modules/@pixi/")
          ) {
            return "engine-pixi";
          }
        },
      },
    },
  },
});
