#!/usr/bin/env bash
set -euo pipefail
umask 077
# Explicit direction; never overwrite differing files or delete anything.
python3 - "${1:-check}" <<'PY'
from pathlib import Path
import sys, shutil
mode=sys.argv[1]
if mode not in ('check','snapshot','restore'): sys.exit('Uso: sync-skills.sh check|snapshot|restore')
h=Path.home(); a=h/'.agents/skills'; b=h/'.codex/global-agents/skills'
names=('agent-os-discover-standards','agent-os-index-standards','agent-os-inject-standards','agent-os-plan-product','agent-os-shape-spec','beads','context7-mcp','semble')
if mode=='restore': a,b=b,a
plan=[]
for name in names:
 for rel in ('SKILL.md', 'agents/openai.yaml') if name=='beads' else ('SKILL.md',):
  src=a/name/rel; dst=b/name/rel
  for p in (src,dst):
   if any(x.is_symlink() for x in (p,*p.parents) if x!=h.parent): sys.exit(f'Symlink non supportato: {p}')
  if not src.is_file(): sys.exit(f'Sorgente mancante: {src}')
  if dst.exists():
   if not dst.is_file() or src.read_bytes()!=dst.read_bytes(): sys.exit(f'Conflitto: {dst}; confrontare e risolvere manualmente')
  elif mode=='check': sys.exit(f'Mancante: {dst}')
  else: plan.append((src,dst))
for src,dst in plan:
 dst.parent.mkdir(parents=True,exist_ok=True)
 with dst.open('xb') as f: f.write(src.read_bytes())
 print('COPIATO',dst)
print('PASS: nove file verificati')
PY
