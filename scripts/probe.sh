#!/bin/bash
run() { rm -f probe.txt; beamtalk test -q --no-warnings --junit out.xml "$1" 2>&1 | grep -E "FAIL|file\(s\)|rror" -A4; cat probe.txt 2>/dev/null; python3 -c "
import xml.etree.ElementTree as E
for c in E.parse('out.xml').getroot().iter('testcase'): print(' ', c.get('time'), c.get('name'))"; }
echo "=== as it is"; run test/runner/mac_probe_test.bt; run test/push/ask_for_test.bt; run test/task/result_task_test.bt
sed -i.bak 's/whileTrue: \[Timer sleep: 50\]/whileTrue: [Timer sleep: 5]/' src/runner/process_group.bt; diff src/runner/process_group.bt.bak src/runner/process_group.bt; rm src/runner/process_group.bt.bak
echo "=== looking each 5 ms"; run test/push/ask_for_test.bt; run test/task/result_task_test.bt
time lsof -b -w -a -d cwd -Fpcn > /dev/null; ps -A | wc -l
exit 0
