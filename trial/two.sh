#!/bin/bash
# Too high a limit, while Ubuntu's automatic updates run.
set -u; REF=$1; T=$(cd "$(dirname "$0")" && pwd); cd /
sudo apt-get update -q >/dev/null; sudo apt-get install -y -q git >/dev/null
sudo git clone -q -b "$REF" https://github.com/jamesc/beamtalk-willow.git /root/beamtalk-willow
sudo mkdir -p /etc/factory; printf 'DISK_GB=60\nMEMORY_GB=16\nFACTORY_REF=%s\n' "$REF" | sudo tee /etc/factory/server.conf
free -g; sudo lslocks -rno COMMAND,PID,PATH
(sudo unattended-upgrade -v >/tmp/uu.log 2>&1; echo "unattended-upgrade ended $(date +%T)" >>/tmp/uu.log) &
sleep 4; sudo lslocks -rno COMMAND,PID,PATH
python3 $T/terminal.py 1500 "sudo /root/beamtalk-willow/server/factory-server setup" 'y/N\]' y | grep -v '^\(Get\|Selecting\|Preparing\|Unpacking\|Setting up\)' | head -80
tail -5 /tmp/uu.log
cat /etc/factory/server.conf; grep RUNS /etc/factory/factory.env; systemctl is-active factory
(sudo python3 -c 'import fcntl,time; l=open("/var/lib/dpkg/lock-frontend","w"); fcntl.lockf(l,fcntl.LOCK_EX); time.sleep(60)') &
sleep 1; python3 $T/terminal.py 300 "sudo factory-server uninstall" 'y/N\]' y | tail -30
