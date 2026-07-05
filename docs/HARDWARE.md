# Hardware

A parts list for a working field build, with notes on the things that actually bite you. You can swap most of it, but these are known-good choices.

## Core

| Part | Notes |
| --- | --- |
| NVIDIA Jetson Nano Developer Kit (4GB) | The whole reason the project exists. The 2GB model works but the 4GB gives you room for a bigger model and swap. |
| 5V/4A barrel jack power supply | Do not power it over micro USB for real work. Under GPU load the board browns out and reboots. Set the J48 jumper for barrel jack power. |
| microSD card, 64GB+, UHS-1 or faster | The OS, the model, and the growing database all live here. A slow card makes everything feel broken. |

## Camera

| Part | Notes |
| --- | --- |
| USB webcam, or a Raspberry Pi Camera v2 (CSI) | A USB camera is the least fuss and shows up as index 0. A CSI camera needs a GStreamer pipeline as the source instead of a plain index. |
| Waterproof housing | If it is going near water, this is not optional. Fog on the lens ends your day. |

## Location

| Part | Notes |
| --- | --- |
| USB GPS dongle (u-blox based) | Cheap ones work fine. They speak NMEA at 9600 baud, which is exactly what the serial provider expects. It shows up as `/dev/ttyUSB0` or `/dev/ttyACM0`. |
| Clear view of the sky | GPS needs it. A first fix outdoors takes up to a minute or two. Indoors it may never lock, which is what the `fixed` provider is for during bench testing. |

## Power in the field

| Part | Notes |
| --- | --- |
| Battery pack or solar + battery | The Nano pulls around 5 to 10 watts depending on load. Size the battery for how long you need to run between charges. |
| DC-DC regulator to a clean 5V/4A | If you power from a 12V battery, regulate it properly. A noisy supply causes the exact same brownout reboots as an undersized one. |

## Nice to have

| Part | Notes |
| --- | --- |
| Small fan on the heatsink | The Nano throttles when hot. In an enclosed case in the sun, you want active cooling. Watch it with `tegrastats`. |
| Cellular or LoRa modem | Only if you want live sync. The whole system is designed to work without one, so this is a convenience, not a requirement. |
| Real-time clock module | The Nano loses track of time without a network. An RTC keeps your timestamps honest when it has been offline and unpowered. |

## A note on power

Most first-time Jetson problems are power problems wearing a costume. Random reboots, a model that loads then dies, the board freezing under load: check the supply before you check anything else. A proper 5V/4A barrel jack supply and the jumper set correctly fixes most of it.

## A note on time

Timestamps matter as much as coordinates here, and the Nano has no battery-backed clock by default. When it boots offline, it may think it is a date in the past until it reaches a network to sync time. If your device spends long stretches offline, add an RTC module or accept that timestamps drift until the next sync. The database stores the time it had at the moment of the sighting, so a wrong clock means wrong times, not missing data.
