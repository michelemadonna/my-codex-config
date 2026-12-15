#!/usr/bin/env bash
set -euo pipefail
umask 077
export COPYFILE_DISABLE=1
H=$(cd "$HOME" && pwd -P)
C="$H/.codex"
[[ ${CODEX_HOME:-$C} == "$C" ]] || { echo 'Solo CODEX_HOME stabile supportato'; exit 1; }
for x in tar zstd python3 lsof pgrep; do command -v "$x" >/dev/null; done
[[ -d "$C" && ! -L "$C" ]]
base=${1:-$H/.local/state/ai-backups/codex}
mkdir -p "$base"; base=$(cd "$base" && pwd -P)
paths=(.codex)
for p in .agents .config/mempalace .mempalace .local/share/serena .config/serena .local/share/context-mode .config/context-mode .local/share/agent-os .cache/semble .config/semble .local/share/code-review-graph .config/code-review-graph .dolt .code-review-graph .beads .config/beads .local/share/beads .config/rtk .local/share/rtk 'Library/Application Support/rtk'; do
  if [[ -e "$H/$p" ]]; then paths+=("$p"); fi
done
# Archive the compatibility link without following it; check the canonical root once.
[[ -L "$H/.context-mode" && -d "$H/.local/share/context-mode" ]] || { echo 'Context Mode: link o destinazione mancanti'; exit 1; }
paths+=(.context-mode)
check_idle() {
  for n in codex Codex codex-cli codex-daemon codex-app-server; do
    if pgrep -u "$(id -u)" -x "$n" >/dev/null; then echo "Processo attivo: $n"; return 1; fi
  done
  python3 - "$H" "${paths[@]}" <<'PY'
import pathlib, subprocess, sys
for rel in sys.argv[2:]:
 p=pathlib.Path(sys.argv[1])/rel
 if rel=='.context-mode':
  target=pathlib.Path(sys.argv[1])/'.local/share/context-mode'
  if not p.is_symlink() or p.resolve()!=target.resolve() or target.is_symlink() or not target.is_dir():
   sys.exit(f'Link Context Mode inatteso: {p}')
  continue
 if p.is_symlink(): sys.exit(f'Symlink radice non supportato: {p}')
 r=subprocess.run(['lsof','-nP','-Fpcfan','+D',str(p)],capture_output=True,text=True)
 if r.returncode not in (0,1) or r.stderr.strip():
  sys.exit(f'Controllo lsof fallito: {p}: {r.stderr}')
 blocked=[]
 records=[]
 pid=None
 command=None
 current=None

 for line in r.stdout.splitlines():
  tag,value=line[:1],line[1:]
  if tag in ('p','f') and current is not None:
   records.append(current)
   current=None
  if tag=='p':
   pid=value
   command=None
  elif tag=='c':
   command=value
  elif tag=='f':
   current={'pid':pid,'command':command,'fd':value}
  elif current is not None:
   current[tag]=value

 if current is not None:
  records.append(current)

 import os
 own_script=pathlib.Path(sys.argv[1]) / '.codex/scripts/backup.sh'

 for rec in records:
  if not rec['fd'][:1].isdigit():
   continue

  own_readonly_script=(
   rec['pid']==str(os.getppid())
   and rec['command']=='bash'
   and rec.get('a')=='r'
   and rec.get('n')==str(own_script)
  )

  if not own_readonly_script:
   blocked.append(rec)
 if blocked:
  print(f'=== DESCRITTORI BLOCCANTI: {p} ===',file=sys.stderr)
  print(r.stdout,file=sys.stderr)
  sys.exit(f'File aperti: {p}: {blocked}')
PY
}
for p in "${paths[@]}"; do case "$base/" in "$H/$p/"*) echo 'Destinazione interna ai dati'; exit 1;; esac; done
check_idle
D=$(mktemp -d "$base/.partial-$(date +%Y%m%d-%H%M%S).XXXXXX")
echo "Backup in preparazione: $D"
flags=(); if [[ $(uname -s) == Darwin ]]; then flags=(--no-xattrs --no-acls --no-fflags --no-mac-metadata); fi
tar ${flags[@]+"${flags[@]}"} -C "$H" -cf - .codex | zstd -T0 -6 -o "$D/codex.tar.zst"
[[ ${#paths[@]} -gt 1 ]]
tar ${flags[@]+"${flags[@]}"} -C "$H" -cf - "${paths[@]:1}" | zstd -T0 -6 -o "$D/external-data.tar.zst"
printf '%s\n' "${paths[@]}" > "$D/paths.txt"
# Preserve the verified historical archive as a separate payload.
L="$H/.local/state/ai-backups/legacy-20261215-194611"
if [[ -d "$L" ]]; then
 (cd "$L"; shasum -a 256 -c SHA256SUMS)
 mkdir "$D/legacy"
 cp "$L/legacy-data.tar.zst" "$L/SHA256SUMS" "$D/legacy/"
else
 echo 'Archivio storico assente: conservarlo separatamente se disponibile' >&2
fi
mkdir "$D/patches"
P="$H/.local/state/ai-backups/mempalace/pr3001-20261215-181559"
if [[ -d "$P" ]]; then cp -R "$P" "$D/patches/mempalace-pr3001"; fi
if [[ -x "$H/.local/share/uv/tools/mempalace/bin/python" ]]; then
 f=$("$H/.local/share/uv/tools/mempalace/bin/python" -c 'import mempalace.hooks_cli as m; print(m.__file__)')
 cp "$f" "$D/patches/hooks_cli.installed.py"
fi
{ date; uname -sm; for x in codex uv bun node npm python3 rtk bd dolt mempalace serena semble code-review-graph; do printf '\n%s\n' "$x"; command -v "$x" || true; if command -v "$x" >/dev/null; then "$x" --version 2>&1 || true; fi; done; if command -v uv >/dev/null; then uv tool list; fi; if [[ -d "$H/.local/share/agent-os/.git" ]]; then git -C "$H/.local/share/agent-os" rev-parse HEAD; fi; } > "$D/inventory.txt"
check_idle
for f in INSTALL.md VALIDATION.md TESTS.md RESTORE.md; do cp "$C/$f" "$D/$f"; done
python3 - "$D" <<'PY'
import hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1]); lines=[]
for f in sorted(p.rglob('*')):
 if f.is_file():
  h=hashlib.sha256()
  with f.open('rb') as s:
   for b in iter(lambda:s.read(1024*1024),b''): h.update(b)
  lines.append(f'{h.hexdigest()}  {f.relative_to(p)}\n')
(p/'SHA256SUMS').write_text(''.join(lines))
PY
bash "$C/scripts/backup-verify.sh" "$D" | tee "$D/verification.log"
check_idle
final="$base/final-${D##*/.partial-}"
mv "$D" "$final"
printf 'BACKUP VERIFICATO: %s\n' "$final"
