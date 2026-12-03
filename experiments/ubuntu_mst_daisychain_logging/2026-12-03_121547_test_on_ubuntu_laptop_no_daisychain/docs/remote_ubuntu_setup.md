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

On Windows PowerShell, copy the public key to Ubuntu, replacing `IP_ADDRESS`
with the target's address:

```powershell
Get-Content "$env:USERPROFILE\.ssh\u2414h_ubuntu.pub" |
  ssh ubuntu@IP_ADDRESS "umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys"
```

Set the same target in the ignored experiment configuration file,
`../config/connection.ini`:

```ini
[ssh]
host_alias = ubuntu@IP_ADDRESS
```

The automated capture also requires noninteractive `sudo`. Run these commands
on Ubuntu, not in Windows PowerShell:

```bash
echo 'ubuntu ALL=(ALL) NOPASSWD: ALL' |
  sudo tee /etc/sudoers.d/99-u2414h-experiment
sudo chmod 440 /etc/sudoers.d/99-u2414h-experiment
sudo visudo -cf /etc/sudoers.d/99-u2414h-experiment
```

The final command must report that the sudoers file parsed successfully.

SCP requires the SFTP subsystem. The live Ubuntu SSH configuration used for
this experiment did not enable it, so append it to the main configuration,
validate the result, and restart SSH:

```bash
echo 'Subsystem sftp /usr/lib/openssh/sftp-server' |
  sudo tee -a /etc/ssh/sshd_config
sudo sshd -t
sudo systemctl restart ssh
```
