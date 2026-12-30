#!/usr/bin/env node
/**
 * Original ZHENYI BlindJudgmentEngine runner (MIT, ZhenYi / Mingli-AI).
 *
 * One-shot:  echo chart.json | node run_judgment.mjs
 * Worker:    node run_judgment.mjs --worker
 *            each stdin line is one chart JSON; each stdout line is one result JSON.
 */
import { createInterface } from 'node:readline';
import { BlindJudgmentEngine } from './core/judgment/BlindJudgmentEngine.js';

const engine = new BlindJudgmentEngine();

function analyze(chart) {
  return engine.analyze(chart);
}

if (process.argv.includes('--worker')) {
  const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
  rl.on('line', (line) => {
    const raw = String(line || '').trim();
    if (!raw) return;
    try {
      process.stdout.write(JSON.stringify(analyze(JSON.parse(raw))) + '\n');
    } catch (err) {
      process.stdout.write(JSON.stringify({ ok: false, message: String(err && err.message || err) }) + '\n');
    }
  });
} else {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  const raw = Buffer.concat(chunks).toString('utf8').trim();
  if (!raw) {
    console.error('empty chart payload');
    process.exit(2);
  }
  process.stdout.write(JSON.stringify(analyze(JSON.parse(raw))));
}
