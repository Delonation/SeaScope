# Running SeaScope as a systemd service

This makes the device do its job on its own: start on boot, restart if it crashes, and log everywhere you can read it later. No screen, no SSH session left open.

## Install

1. Edit `seascope.service` and set the three values near the top to match your device:
   - `User` (the account SeaScope runs as)
   - `WorkingDirectory` (where you cloned the repo)
   - the paths in `ExecStart` and the `PYTHONPATH` environment line

2. Copy it into place and enable it:

   ```bash
   sudo cp deploy/systemd/seascope.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now seascope
   ```

`enable --now` both turns it on for future boots and starts it right now.

## Check on it

```bash
systemctl status seascope       # is it running?
journalctl -u seascope -f        # follow the live logs
journalctl -u seascope --since today
```

## Common commands

```bash
sudo systemctl restart seascope  # after changing the config
sudo systemctl stop seascope     # stop it for now
sudo systemctl disable seascope  # stop it starting on boot
```

## If it will not start

- Run the exact `ExecStart` command by hand as the same user and read the error.
- Double check the paths in the unit file. A wrong `WorkingDirectory` is the usual culprit.
- If it cannot import the package, either `pip install -e .` in the repo or make sure the `PYTHONPATH` line points at the `src` folder.
- If it cannot read the GPS, add the user to the `dialout` group (`sudo usermod -a -G dialout <user>`) and reboot.
