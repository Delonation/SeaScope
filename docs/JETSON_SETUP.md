# Running SeaScope on the NVIDIA Jetson Nano

The Nano is the device this project was built for. It is small, it sips power, and it has a real GPU, which is exactly what you want for detection out in the field. It is also a little fussy to set up because it is an ARM64 board with an older CUDA stack, so the usual `pip install torch` does not work. This walks through it start to finish.

Budget an afternoon the first time. After that, cloning an SD card takes ten minutes.

## What you need

- Jetson Nano Developer Kit (the 4GB model is fine)
- A good power supply. Use a 5V/4A barrel jack, not micro USB, or the board will brown out under load. Set the jumper for barrel jack power.
- A fast microSD card, 64GB or larger, UHS-1 or better
- A USB or CSI camera
- A USB GPS dongle (most cheap u-blox based ones work, they speak NMEA)
- A network connection for setup only. The device runs offline afterward.

The full parts list with notes is in [HARDWARE.md](HARDWARE.md).

## Step 1: flash JetPack

Download the JetPack SD card image from NVIDIA and flash it with Balena Etcher. JetPack 4.6.x is the well-trodden path for the Nano and ships with CUDA, cuDNN, TensorRT, and OpenCV already built for the board. Boot it, finish the Ubuntu setup, and connect to your network.

Confirm CUDA is there:

```bash
nvcc --version
```

## Step 2: make some swap

The Nano has 4GB of RAM and installing PyTorch will run it out. Add swap so the install does not get killed:

```bash
sudo fallocate -l 4G /var/swapfile
sudo chmod 600 /var/swapfile
sudo mkswap /var/swapfile
sudo swapon /var/swapfile
echo '/var/swapfile swap swap defaults 0 0' | sudo tee -a /etc/fstab
```

## Step 3: install PyTorch from NVIDIA's wheel

This is the step that trips everyone up. PyTorch for the Nano does not come from PyPI. It comes from a prebuilt wheel NVIDIA publishes that matches your JetPack version. Find the right one on the NVIDIA developer forum thread "PyTorch for Jetson", download it, and install it:

```bash
sudo apt-get install -y python3-pip libopenblas-base libopenmpi-dev
# The exact filename depends on your JetPack version. Get it from NVIDIA.
pip3 install torch-<version>-cp38-cp38-linux_aarch64.whl
```

Then build torchvision from source to match the torch version you just installed. Pick the torchvision version that pairs with your torch (the NVIDIA thread lists the pairs):

```bash
sudo apt-get install -y libjpeg-dev zlib1g-dev
git clone --branch v0.<matching> https://github.com/pytorch/vision torchvision
cd torchvision
export BUILD_VERSION=0.<matching>
python3 setup.py install --user
cd ..
```

Check it worked and that CUDA is visible to torch:

```bash
python3 -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

You want that to print your version and `True`.

## Step 4: install SeaScope

OpenCV is already on the system from JetPack, and torch is now installed, so you only need the lighter dependencies:

```bash
git clone https://github.com/Delonation/CA-Sea.git
cd CA-Sea
pip3 install -r requirements-jetson.txt
pip3 install -e .
```

Note that `requirements-jetson.txt` deliberately does not list torch, torchvision, or opencv-python, because those come from NVIDIA and the system, not PyPI. Installing the PyPI versions on top would break things.

## Step 5: convert the model to TensorRT

Plain PyTorch inference works but leaves a lot of speed on the table. TensorRT is NVIDIA's optimized runtime and it makes a real difference on the Nano. Convert the weights once:

```bash
seascope export-model models/yolov8s-oiv7.pt --format engine --half
```

`--half` uses FP16, which the Nano handles well and which roughly doubles throughput. This produces a `.engine` file. Point the config at it:

```yaml
detector:
  weights: models/yolov8s-oiv7.engine
```

The first TensorRT build is slow because it profiles the hardware. That is normal and only happens once.

## Step 6: wire up the camera and GPS

Find your camera. A USB camera is usually index 0:

```yaml
pipeline:
  source: "0"
  display: false
```

Find your GPS. Plug in the dongle and look for it:

```bash
ls /dev/ttyUSB* /dev/ttyACM*
```

Set that port and switch the provider to serial:

```yaml
gps:
  provider: serial
  serial_port: /dev/ttyUSB0
  baud_rate: 9600
```

Give yourself permission to read the serial port without sudo:

```bash
sudo usermod -a -G dialout $USER
# log out and back in for it to take effect
```

Do a first run by hand to make sure it all comes together:

```bash
seascope run --no-display
```

You should see the model load, the GPS report a fix once it locks on (this can take a minute outdoors with a clear sky view), and sightings print as they happen.

## Step 7: run it as a service

You do not want to be SSHed in for this to work. Install the systemd unit so it starts on boot and restarts itself if it ever crashes. See [deploy/systemd/README.md](../deploy/systemd/README.md) for the exact steps. The short version:

```bash
sudo cp deploy/systemd/seascope.service /etc/systemd/system/
# edit the paths and user in the file to match your setup
sudo systemctl daemon-reload
sudo systemctl enable --now seascope
```

Check on it any time with:

```bash
systemctl status seascope
journalctl -u seascope -f
```

## Step 8: turn on sync (optional)

If you want the device to phone home when it has a connection, set the endpoint in the config:

```yaml
sync:
  enabled: true
  endpoint: https://your-server.example.com/api/sightings
  api_token: your-token
```

It will hold everything locally while offline and push the backlog whenever it gets a signal. You do not lose anything in the meantime.

## Performance notes

- `yolov8n-oiv7.pt` is the fastest model. `yolov8s-oiv7.pt` is a good balance. `yolov8l-oiv7.pt` is the most accurate but slow on the Nano, so save it for a desktop.
- Bump `detector.frame_stride` to 2 or 3 to run the model on every second or third frame. Turtles do not move fast, so you rarely miss one, and the preview stays smooth.
- Keep `display: false` in the field. Drawing to a screen you cannot see is wasted work.
- Watch the temperature with `tegrastats`. If it throttles, add a fan.
