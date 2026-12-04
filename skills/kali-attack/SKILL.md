---
name: kali-attack
description: Full offensive attack-chain execution (Recon -> Vulnerability Exploitation -> Post-Exploitation/Privesc) using OffSec Kali Linux MCP tools.
---

# Kali MCP Offensive Attack-Chain Superpower

Execute an end-to-end offensive assessment against an authorized target using OffSec Kali Linux MCP tools.

## Pre-Flight & Workspace Setup
1. Confirm target IP/domain/CIDR is explicitly within authorized scope.
2. Create `./recon/` and `./exploits/` (`mkdir -p ./recon ./exploits`) to capture all logs, loot, and payloads outside app source trees.

## Phase 1: Rapid Service & Attack-Surface Discovery
1. Delegate to `offsec` (`gpt-6.2-sol` xhigh) to run fast full-port/service discovery via Kali MCP (`nmap -Pn -sC -sV --min-rate 2000 -p- -oN ./recon/nmap_full.txt <target>`).
2. Parse open ports, software versions, and potential exploit vectors from `./recon/nmap_full.txt`.

## Phase 2: Active Enumeration & Exploitation
Based on discovered services, actively probe and exploit high-probability vectors saving outputs to `./recon/`:
- **Web / API:** Fuzz hidden endpoints/parameters (`ffuf`), fingerprint stack (`whatweb`/`nuclei`), test auth bypass, JWT tampering, SSRF, SSTI, file upload, and SQLi (`sqlmap --batch --level=3`).
- **Active Directory / SMB / Kerberos:** Enumerate null/guest access, SMB shares, RPC, LDAP, AS-REP Roasting / Kerberoasting (`netexec`, `impacket-GetNPUsers`, `impacket-GetUserSPNs`, `enum4linux-ng`).
- **Network Services (SSH/FTP/Redis/WinRM):** Check anonymous access, default/sprayed credentials (`hydra`/`netexec`), and known service CVEs (`searchsploit`).

## Phase 3: Foothold, Post-Exploitation & Privilege Escalation
1. Upon gaining initial access or valid credentials, enumerate local privilege escalation vectors:
   - **Linux:** SUID/SGID binaries, `sudo -l`, capabilities, cron jobs, writable paths, kernel/service misconfigs (`linpeas` or targeted Bash/Zsh checks).
   - **Windows/AD:** `whoami /priv`, unquoted service paths, AlwaysInstallElevated, scheduled tasks, ACL abuse, DPAPI/LSASS opportunities (targeted PowerShell checks without interactive aliases).
2. Capture objective proof (`id`, `whoami`, flag/hash verification) in `./recon/proof.txt`.

## Phase 4: Kill-Chain Report
Output a concise offensive report (max 250 words):
- **Compromised Vectors & Foothold**
- **Privilege Escalation Path**
- **Exact Commands / Payloads Used**
- **Prioritized Remediation**
