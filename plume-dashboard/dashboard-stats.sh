#!/bin/bash
# Writes /var/www/dashboard/stats.json for the Plume Dashboard server widget.
# Contract: {"ts": epoch, "cpu_pct": n, "mem_pct": n, "disk_pct": n}
read _ u n s i w irq sirq st _rest < /proc/stat
t1=$((u + n + s + i + w + irq + sirq + st)); id1=$i
sleep 1
read _ u n s i w irq sirq st _rest < /proc/stat
t2=$((u + n + s + i + w + irq + sirq + st)); id2=$i
dt=$((t2 - t1)); di=$((id2 - id1))
if [ "$dt" -gt 0 ]; then cpu_pct=$((100 * (dt - di) / dt)); else cpu_pct=0; fi
mem_pct=$(free | awk '/^Mem:/ {printf "%d", $3 * 100 / $2}')
disk_pct=$(df / | awk 'NR==2 {gsub(/%/, "", $5); print $5}')
printf '{"ts": %s, "cpu_pct": %s, "mem_pct": %s, "disk_pct": %s}\n' \
  "$(date +%s)" "$cpu_pct" "$mem_pct" "$disk_pct" \
  > /var/www/dashboard/stats.json.tmp
mv /var/www/dashboard/stats.json.tmp /var/www/dashboard/stats.json
chmod 644 /var/www/dashboard/stats.json
