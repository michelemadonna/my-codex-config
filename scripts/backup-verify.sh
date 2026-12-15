#!/usr/bin/env bash
set -euo pipefail
umask 077
D=$(cd "${1:?Indicare directory backup}" && pwd -P)
cd "$D"
if command -v sha256sum >/dev/null; then sha256sum -c SHA256SUMS; else shasum -a 256 -c SHA256SUMS; fi
V=$(mktemp -d "${TMPDIR:-/tmp}/codex-verify.XXXXXX")
trap 'rm -rf -- "$V"' EXIT
for a in codex external-data; do
 zstd -t "$D/$a.tar.zst"
 zstd -dc "$D/$a.tar.zst" | tar -xf - -C "$V"
done
python3 - "$V" "$D" <<'PY'
import pathlib,sqlite3,sys
r=pathlib.Path(sys.argv[1]); n=bad=0
backup=pathlib.Path(sys.argv[2])
paths=(backup/'paths.txt').read_text().splitlines()
if '.context-mode' in paths:
 link=r/'.context-mode'
 target=r/'.local/share/context-mode'
 if not link.is_symlink() or not target.is_dir() or target.is_symlink():
  sys.exit('Link Context Mode o directory canonica mancanti')
 import os
 raw=pathlib.Path(os.readlink(link))
 # Absolute links refer to the original home, not the extraction directory.
 if raw.is_absolute():
  valid=raw.parts[-3:]==('.local','share','context-mode')
 else:
  valid=raw==pathlib.Path('.local/share/context-mode')
 if not valid: sys.exit(f'Link Context Mode inatteso: {raw}')
 print('PASS link Context Mode:',raw)
for rel in paths:
 p=r/rel
 if not p.exists() and not p.is_symlink(): sys.exit(f'Percorso archiviato mancante: {rel}')
for rel in ['.codex/config.toml','.codex/AGENTS.md','.codex/hooks.json','.codex/sessions','.codex/archived_sessions','.codex/memories','.codex/agents','.codex/plugins','.config/mempalace/palace/chroma.sqlite3']:
 if not (r/rel).exists(): sys.exit(f'Mancante: {rel}')
for p in sorted(r.rglob('*')):
 if p.is_symlink() or not p.is_file(): continue
 with p.open('rb') as f: header=f.read(16)
 if header!=b'SQLite format 3\x00' and p.suffix not in ('.sqlite','.sqlite3','.db'): continue
 n+=1
 try:
  if header!=b'SQLite format 3\x00': raise ValueError('Header SQLite non valido')
  with sqlite3.connect(str(p),timeout=10) as c:
   rows=c.execute('PRAGMA integrity_check').fetchall()
  if rows!=[('ok',)]: raise ValueError(str(rows))
  print('PASS',p.relative_to(r))
 except Exception as e:
  bad+=1; print('FAIL',p.relative_to(r),e)
print(f'Database: {n}; falliti: {bad}')
sys.exit(int(not n or bool(bad)))
PY
