#!/usr/bin/env node
/**
 * Generates CSS custom properties from matchpulse-design-tokens.json
 * Run with: node scripts/generate-tokens.js
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const ROOT_DIR = path.resolve(__dirname, '..');
const TOKENS_JSON_PATH = path.join(ROOT_DIR, 'matchpulse-design-tokens.json');
const OUTPUT_CSS_PATH = path.join(ROOT_DIR, 'frontend', 'src', 'styles', 'tokens.css');

if (!fs.existsSync(TOKENS_JSON_PATH)) {
  console.error(`Tokens file not found at ${TOKENS_JSON_PATH}`);
  process.exit(1);
}

const tokens = JSON.parse(fs.readFileSync(TOKENS_JSON_PATH, 'utf-8'));

function resolvePath(obj, pathParts) {
  let curr = obj;
  for (const part of pathParts) {
    if (!curr || typeof curr !== 'object') return null;
    curr = curr[part];
  }
  if (curr && typeof curr === 'object' && 'value' in curr) {
    return curr.value;
  }
  return curr;
}

function resolveAlias(val, root) {
  if (typeof val !== 'string') return val;
  const aliasRegex = /\{([^}]+)\}/g;
  return val.replace(aliasRegex, (_, ref) => {
    const parts = ref.split('.');
    const resolved = resolvePath(root, parts);
    if (resolved === null || resolved === undefined) {
      console.warn(`Could not resolve alias: ${ref}`);
      return `{${ref}}`;
    }
    return resolveAlias(resolved, root);
  });
}

const cssVariables = [];

function walkTokens(node, path = []) {
  if (!node || typeof node !== 'object') return;

  // Skip top-level metadata
  if (path.length === 0) {
    for (const key of Object.keys(node)) {
      if (['$schema', 'name', 'description', 'version'].includes(key)) continue;
      walkTokens(node[key], [key]);
    }
    return;
  }

  // Handle typography textStyles: e.g. path is ['typography', 'textStyles']
  if (path.length === 2 && path[0] === 'typography' && path[1] === 'textStyles') {
    for (const [styleName, styleProps] of Object.entries(node)) {
      for (const [prop, val] of Object.entries(styleProps)) {
        const varName = `--mp-text-style-${styleName}-${prop}`;
        const resolvedValue = resolveAlias(val, tokens);
        cssVariables.push(`  ${varName}: ${resolvedValue};`);
      }
    }
    return;
  }

  // If node has a 'value' property
  if ('value' in node) {
    const rawVal = node.value;
    // Skip free-form human guideline text tokens that are not CSS values
    if (path[0] === 'accessibility' && ['colorNotOnlySignal', 'contrastTarget'].includes(path[path.length - 1])) {
      return;
    }
    if (path[0] === 'motion' && path[path.length - 1] === 'reducedMotion') {
      return;
    }

    const varName = '--mp-' + path.join('-');
    const resolvedValue = resolveAlias(rawVal, tokens);
    cssVariables.push(`  ${varName}: ${resolvedValue};`);
    return;
  }

  for (const [key, child] of Object.entries(node)) {
    walkTokens(child, [...path, key]);
  }
}

walkTokens(tokens);

const header = `/**
 * Do not edit directly.
 * Generated from matchpulse-design-tokens.json via scripts/generate-tokens.js
 */

:root {
${cssVariables.join('\n')}
}
`;

fs.mkdirSync(path.dirname(OUTPUT_CSS_PATH), { recursive: true });
fs.writeFileSync(OUTPUT_CSS_PATH, header, 'utf-8');
console.log(`Generated design tokens CSS at: ${OUTPUT_CSS_PATH}`);
