#!/bin/bash
# A stock Ubuntu Server 26.04 in KVM: vm.sh up | run COMMAND... | wait
set -eu
D=/mnt/vm; [ -d $D ] || D=$HOME/vm
SSH="ssh -i $HOME/vmkey -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR ann@127.0.0.1"
case $1 in
up)
  sudo mkdir -p $D; sudo chown "$USER" $D
  sudo apt-get update -q >/dev/null; sudo apt-get install -y -q qemu-system-x86 qemu-utils genisoimage >/dev/null
  ssh-keygen -q -t ed25519 -N '' -f ~/vmkey
  curl -fsSL -o $D/base.img https://cloud-images.ubuntu.com/releases/26.04/release/ubuntu-26.04-server-cloudimg-amd64.img
  qemu-img create -q -f qcow2 -b $D/base.img -F qcow2 $D/disk.img 120G
  cat >$D/user-data <<U
#cloud-config
hostname: server
ssh_pwauth: false
users:
  - {name: ann, shell: /bin/bash, sudo: "ALL=(ALL) NOPASSWD:ALL", ssh_authorized_keys: ["$(cat ~/vmkey.pub)"]}
  - {name: bob, shell: /bin/bash, sudo: "ALL=(ALL) ALL", lock_passwd: false, plain_text_passwd: madeup-password}
U
  echo 'instance-id: one' >$D/meta-data
  genisoimage -quiet -o $D/seed.iso -V cidata -r -J $D/user-data $D/meta-data
  sudo nohup qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m ${VM_MB:-12288} -drive file=$D/disk.img,if=virtio,cache=unsafe,discard=unmap \
    -drive file=$D/seed.iso,if=virtio,format=raw,readonly=on -nic user,model=virtio,hostfwd=tcp:127.0.0.1:2222-:22 \
    -display none -serial file:$D/console.log >$D/qemu.log 2>&1 &
  "$0" wait ;;
wait) for _ in $(seq 100); do $SSH true 2>/dev/null && exit 0; sleep 3; done; tail -30 $D/console.log $D/qemu.log; exit 1 ;;
run) shift; $SSH "$@" ;;
esac
