mkdir -p out; export HERE=$PWD
git config --global user.name x; git config --global user.email x@example.com
python3 probe/probe.py watch base & W=$!
python3 scripts/check_sandbox.py read edit -v > out/check-base.txt 2>&1; tail -30 out/check-base.txt
kill $W
python3 probe/probe.py patch
just build
python3 probe/probe.py watch closed & W=$!
python3 scripts/check_sandbox.py read edit -v > out/check-closed.txt 2>&1; tail -30 out/check-closed.txt
kill $W
python3 probe/probe.py run > out/probes.txt 2>&1
cat out/probes.txt
