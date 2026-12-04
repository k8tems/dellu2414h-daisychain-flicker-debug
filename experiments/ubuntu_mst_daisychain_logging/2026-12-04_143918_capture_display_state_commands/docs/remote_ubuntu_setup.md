# Remote Ubuntu setup

On Ubuntu, install and start the SSH server:

```bash
sudo apt update
sudo apt install -y openssh-server
sudo systemctl start ssh
systemctl is-active ssh
```

Set an initial password for the `ubuntu` user. This is needed for the first SSH
login that copies the controller's public key:

```bash
passwd
```

Add the static target to the global Windows SSH configuration at
`$env:USERPROFILE\.ssh\config`:

```sshconfig
Host u2414h-live
    HostName STATIC_IP_ADDRESS
    User ubuntu
    IdentityFile ~/.ssh/id_ed25519
```

Set the same alias in the ignored experiment configuration file,
`../config/connection.ini`:

```ini
[ssh]
host_alias = u2414h-live
```

From the experiment directory on Windows, prepare key-based SSH access and
noninteractive `sudo`:

```powershell
python prepare_ssh.py
```

The script first appends `$env:USERPROFILE\.ssh\id_ed25519.pub` to the live
Ubuntu user's `~/.ssh/authorized_keys`. Enter the Ubuntu login password when
SSH prompts for it. It then runs the following commands on Ubuntu; enter the
Ubuntu `sudo` password when prompted:

```bash
echo 'ubuntu ALL=(ALL) NOPASSWD: ALL' |
  sudo tee /etc/sudoers.d/99-u2414h-experiment
sudo chmod 440 /etc/sudoers.d/99-u2414h-experiment
sudo visudo -cf /etc/sudoers.d/99-u2414h-experiment
```

The final command must report that the sudoers file parsed successfully. The
script exits with an error if key installation or any sudo setup command fails.

If the static IP was previously used by another live Ubuntu boot and SSH reports
a changed host key, confirm that the OS was intentionally recreated, remove the
stale entry with `ssh-keygen -R STATIC_IP_ADDRESS`, and run `prepare_ssh.py`
again.

SCP requires the SFTP subsystem. The live Ubuntu SSH configuration used for
this experiment did not enable it, so append it to the main configuration,
validate the result, and restart SSH:

```bash
echo 'Subsystem sftp /usr/lib/openssh/sftp-server' |
  sudo tee -a /etc/ssh/sshd_config
sudo sshd -t
sudo systemctl restart ssh
```
