# Runs once after power on. Gives the Pico of the switch panel a name of its own,
# so the Pi does not mistake it for the Pico of the keyboard, and a second
# serial port which carries nothing but the messages of the panel.
# Needs CircuitPython 8 or newer. Unplug and plug in again after a change.
import supervisor
import usb_cdc

supervisor.set_usb_identification(manufacturer="DSKY", product="DSKY_Panel")
usb_cdc.enable(console=True, data=True)
