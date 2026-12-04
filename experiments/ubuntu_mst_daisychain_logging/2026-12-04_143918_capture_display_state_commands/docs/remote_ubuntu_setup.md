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

Set the same target in the ignored experiment configuration file,
`../config/connection.ini`:

```ini
[ssh]
host_alias = ubuntu@IP_ADDRESS
```

On Windows PowerShell, copy the public key to Ubuntu

TODO:
When I run the following commands, if the same ip addr is in known_hosts, it gets flagged as suspicious activity. How do I configure this ssh session so that it doesn't get flagged?
Also, I shoould create a wrapper script for the following command.
I think I could just make it so that the user is prompted to modify known_hosts if we see the known_hosts errors. Then after he user modifies known_hosts, they could run the script again.
Would probably be helpful if we specify which ip we need the user to delete from known_hosts.
It's best if there's like a temporary bypass for this though since this OS will be deleted(no persistence).

```
notepad "$env:USERPROFILE\.ssh\known_hosts"   
```

```powershell
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub" |
  ssh ubuntu@IP_ADDRESS "umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys"
```

The automated capture also requires noninteractive `sudo`. Run these commands
on Ubuntu, not in Windows PowerShell:

TODO: can't we just make this part of an automated setup?
If the password is prompted, relay it to the user.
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
