# Tries to make the lookup of beamtalk-exec fail.
E1=$(dirname "$(command -v beamtalk)")/beamtalk-exec; ls -l "$E1"
LIB=$(dirname "$(find -L ${BTLIB:-/usr/local/lib/beamtalk} -name beamtalk_exec_port.beam | head -1)")
PA=$(find -L ${BTLIB:-/usr/local/lib/beamtalk} -type d -name ebin | sed 's/^/-pa /' | tr '\n' ' ')
export BEAMTALK_EXEC_PORT_BIN=$E1
mkdir -p "$TMPDIR/p" && cp .github/tmp/probe.erl "$TMPDIR/p" && cd "$TMPDIR/p" && erlc probe.erl
sysctl kern.maxfilesperproc kern.maxfiles kern.maxprocperuid
for what in ${PARTS:-files cwd load}; do echo "== $what"; (ulimit -n 256; ulimit -n; erl -noshell $PA -pa . -s probe $what -s init stop 2>&1 | grep -v "Opening exec port" | tail -40); done
echo "== load while the program is installed again"
mkdir pre; cp "$E1" pre/a; cp "$E1" pre/exec; export BEAMTALK_EXEC_PORT_BIN=$PWD/pre/exec
(for i in $(seq 200); do cp pre/a pre/new; mv pre/exec pre/old; mv pre/new pre/exec; sleep 0.05; done) & 
PATH=$(echo "$PATH" | sed 's#/usr/local/bin#/nope#g') "$(command -v erl)" -noshell $PA -pa . -s probe load -s init stop 2>&1 | tail -20
