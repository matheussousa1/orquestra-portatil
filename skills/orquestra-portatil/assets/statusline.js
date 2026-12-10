#!/usr/bin/env node
/**
 * Statusline customizada para Claude Code (Windows-friendly, só usa Node.js nativo).
 *
 * Mostra: modelo (+ effort / fast / thinking) | pasta + branch | contexto |
 *         custo | limite 5h e 7d com tempo até o reset | PR aberto | tempo decorrido
 *
 * O payload de entrada é o documentado em `/statusline` (claude.exe 2.1.x):
 * model, workspace, context_window, cost, effort, thinking, fast_mode,
 * rate_limits.{five_hour,seven_day,spend_limit}, prompt_cache, pr, worktree, vim.
 *
 * Instalação: `orquestra.py barra --apply` copia este arquivo para
 * ~/.claude/orquestra-statusline.js e grava statusLine.command no settings.json.
 * Codex e Gemini não rodam script: o mesmo comando configura a lista de itens
 * equivalente no rodapé de cada um.
 */

const { execFileSync } = require('node:child_process');

let raw = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => (raw += chunk));
process.stdin.on('end', () => {
  try {
    process.stdout.write(render(JSON.parse(raw)));
  } catch (err) {
    // Nunca deixa a statusline quebrar a sessão — mostra o erro de forma discreta
    process.stdout.write(`statusline erro: ${err.message}`);
  }
});

// --- Cores ANSI (funcionam no Windows Terminal / PowerShell 7) ---
const RESET = '\x1b[0m';
const BOLD = '\x1b[1m';
const DIM = '\x1b[2m';
const RED = '\x1b[31m';
const GREEN = '\x1b[32m';
const YELLOW = '\x1b[33m';
const BLUE = '\x1b[34m';
const MAGENTA = '\x1b[35m';
const CYAN = '\x1b[36m';

/** Verde < 70, amarelo < 90, vermelho acima — a mesma escala para contexto e limites. */
function heat(p) {
  return p < 70 ? GREEN : p < 90 ? YELLOW : RED;
}

function bar(p, width = 10) {
  const filled = Math.max(0, Math.min(width, Math.round((p / 100) * width)));
  return '█'.repeat(filled) + '░'.repeat(width - filled);
}

/** "2h14m" / "9m" — usado tanto para tempo decorrido quanto para tempo até o reset. */
function humanize(totalSec, withSeconds = false) {
  const s = Math.max(0, Math.floor(totalSec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h${String(m).padStart(2, '0')}m`;
  return withSeconds ? `${m}m${s % 60}s` : `${m}m`;
}

/**
 * O branch não vem no payload (só `worktree.branch`, e só em sessão --worktree),
 * então é lido do git. `--no-optional-locks` porque a statusline roda a cada
 * render e não pode disputar o index com um comando do usuário.
 */
function gitBranch(dir) {
  if (!dir) return null;
  try {
    const out = execFileSync(
      'git',
      ['-C', dir, '--no-optional-locks', 'branch', '--show-current'],
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'], timeout: 800 },
    );
    return out.trim() || null;
  } catch {
    return null; // fora de repo, git ausente, ou detached HEAD
  }
}

function contextPct(data) {
  const cw = data.context_window || {};
  if (typeof cw.used_percentage === 'number') return Math.round(cw.used_percentage);
  if (cw.total_input_tokens != null && cw.context_window_size) {
    const used = (cw.total_input_tokens || 0) + (cw.total_output_tokens || 0);
    return Math.round((used / cw.context_window_size) * 100);
  }
  return null;
}

/** "5h 61% ⟳1h12m" — % da janela e quanto falta para ela zerar. */
function limitSegment(label, window, now) {
  if (!window || typeof window.used_percentage !== 'number') return null;
  const pct = Math.round(window.used_percentage);
  const parts = [`${DIM}${label}${RESET} ${heat(pct)}${pct}%${RESET}`];
  if (typeof window.resets_at === 'number') {
    parts.push(`${DIM}⟳${humanize(window.resets_at - now)}${RESET}`);
  }
  return parts.join(' ');
}

function modelSegment(data) {
  const name = data.model?.display_name || data.model?.id || 'Claude';
  let out = `${CYAN}${BOLD}${name}${RESET}`;
  // effort só existe em modelos com reasoning; xhigh/max ganham destaque
  const level = data.effort?.level;
  if (level) {
    const color = level === 'xhigh' || level === 'max' ? MAGENTA : DIM;
    out += ` ${color}·${level}${RESET}`;
  }
  if (data.fast_mode) out += ` ${YELLOW}⚡${RESET}`;
  if (data.thinking?.enabled === false) out += ` ${DIM}(no-think)${RESET}`;
  return out;
}

function prSegment(pr) {
  if (!pr?.number) return null;
  const label = pr.kind === 'mr' ? `!${pr.number}` : `#${pr.number}`;
  const color = pr.review_state === 'approved' ? GREEN
    : pr.review_state === 'changes_requested' ? RED
    : pr.review_state === 'draft' ? DIM : BLUE;
  return `${color}${label}${RESET}`;
}

function render(data) {
  const now = Math.floor(Date.now() / 1000);
  const parts = [modelSegment(data)];

  const cwdFull = data.workspace?.current_dir || data.cwd || '';
  const cwd = cwdFull.split(/[\/]/).filter(Boolean).pop() || '';
  if (cwd) {
    // worktree.branch é autoritativo em sessão --worktree; senão pergunta ao git
    const branch = data.worktree?.branch || gitBranch(cwdFull);
    let seg = `${DIM}📁 ${cwd}${RESET}`;
    if (branch) seg += ` ${MAGENTA}${BOLD}⎇ ${branch}${RESET}`;
    parts.push(seg);
  }

  const pct = contextPct(data);
  if (pct != null) parts.push(`${DIM}ctx${RESET} ${heat(pct)}${bar(pct)} ${pct}%${RESET}`);

  const cost = data.cost?.total_cost_usd;
  if (typeof cost === 'number') parts.push(`💰 $${cost.toFixed(3)}`);

  const five = limitSegment('5h', data.rate_limits?.five_hour, now);
  if (five) parts.push(five);
  const week = limitSegment('7d', data.rate_limits?.seven_day, now);
  if (week) parts.push(week);
  const spend = limitSegment('$lim', data.rate_limits?.spend_limit, now);
  if (spend) parts.push(spend);

  const pr = prSegment(data.pr);
  if (pr) parts.push(pr);

  const durMs = data.cost?.total_duration_ms;
  if (typeof durMs === 'number') parts.push(`⏱ ${humanize(durMs / 1000, true)}`);

  return parts.join(`  ${DIM}│${RESET}  `);
}
