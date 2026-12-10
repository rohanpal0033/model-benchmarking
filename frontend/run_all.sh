#!/bin/bash
set -e

echo "==> Installing frontend dependencies"
npm install

echo "==> TypeScript/Vite production build"
npm run build

echo "==> Frontend unit tests"
npm test

echo "==> Starting frontend"
npm run dev
