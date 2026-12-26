# Runs the affected tests, those of Git LFS with three kinds of git settings.
sw_vers; /bin/sh --version | head -1; git --version; git lfs version; ulimit -n
git config --show-origin --get-regexp 'filter.lfs' ; which git-lfs
echo "== ulimit -f unit"; for sh in /bin/sh /bin/bash /bin/dash /bin/zsh; do
  $sh -c 'ulimit -f 10; head -c 100000 /dev/zero > /tmp/u' 2>/dev/null; echo "$sh: $(wc -c < /tmp/u) bytes for 10 blocks"; done
beamtalk build > /dev/null 2>&1; echo "build $?"
fails=0
t() { echo "::group::$1 $2"; HOME=$3 beamtalk test $2 > log 2>&1; r=$?; tail -150 log; echo "::endgroup::"; grep -E "tests, .*passed" log | tail -3; echo "== $1 $2: exit $r"; [ $r = 0 ] || fails=1; }
mkdir -p h/with h/without h/lost
HOME=$PWD/h/with git lfs install --skip-repo
cat h/with/.gitconfig
printf '[filter "lfs"]\n\tclean = /nowhere/git-lfs clean -- %%f\n\tsmudge = /nowhere/git-lfs smudge -- %%f\n\tprocess = /nowhere/git-lfs filter-process\n\trequired = true\n' > h/lost/.gitconfig
for h in with without lost; do t "lfs $h" test/runner/workspace_diff_test.bt $PWD/h/$h; done
for f in test/imports/import_cache_test.bt test/push/push_clone_unusual_test.bt test/push/push_clone_test.bt test/task/push_task_test.bt; do t plain $f $HOME; done
exit $fails
