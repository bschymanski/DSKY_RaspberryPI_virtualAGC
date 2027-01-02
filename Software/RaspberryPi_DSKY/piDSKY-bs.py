#!/usr/bin/python3
# Copyright:	None, placed in the PUBLIC DOMAIN by its author (Ron Burkey)
# Filename: 	piDSKY.py
# Purpose:	This is an illustration of how to use the skeleton peripheral program 
#		piPeripheral.py to create a simple simulated DSKY.
# Reference:	http://www.ibiblio.org/apollo/developer.html
# Mod history:	2017-11-17 RSB	Began.
#               2017-11-21 RSB	Updated with some fixes to the PRO and NOUN
#				keys that had been identified for piDSKY2.py.
#		2017-12-02 RSB	Replaced the entire program with a stripped form
#				of piDSKY2.py (in which all hardware-specific stuff
#				has been removed), because it was easier than 
#				back-porting bug-fixes.
#		2018-01-06 MAS	Switched the TEMP light to use channel 163 instead
#				of channel 11.
#
# Note that certain functionality (I think the code for get_char_keyboard_nonblock)
# might not work under Windows, but everything should
# presumably work in Linux, Raspbian, Mac OS X, etc.
#
# In this skeleton form, the script acts as kind of a console-based DSKY, in which
# you can use keyboard keys (0 1 2 3 4 5 6 7 8 9 + - V N C P K R Enter) as surrogates
# for DSKY pushbuttons, and all DSKY-related outputs from yaAGC are simply parsed and
# displayed in textual form, though the idea is that in general, you'd rip out all of 
# that DSKY-specific stuff and replace it with whatever you wanted.
#
# The parts which need to be modified to be target-system specific are the 
# outputFromAGC() and inputsForAGC() functions, which are in the section *after* the following
# section.  The immediately following section, on the other hand, has some utility functions I use
# for the default outputFromAGC() and inputsForAGC() functions I provide, and
# can be deleted if they're not useful for the specific implementation desired.
#
# To run the program in its present form, you have to use yaAGC, and optionally
# yaDSKY2 (if you want to see the graphical DSKY and piPeripheral.py working in
# parallel).  To do that, assuming you had a directory setup in which all of the
# appropriate files could be found, you could run (presumably from different consoles)
#
#	yaDSKY2 --cfg=LM.ini --port=19797
#	yaAGC --core=Luminary099.bin --port=19797 --cfg=LM.ini
#	piDSKY.py
#
# If you didn't want to use yaDSKY2, then this stuff could all be run in a pure
# command-line environment without a GUI desktop.

import time
import os
import subprocess
import signal
import sys
import argparse
import threading
import termios
import fcntl
import socket
import select
import serial
from time import sleep, strftime
from datetime import datetime
import board
import neopixel
#import PySimpleGUI as sg
import struct
import RPi.GPIO as GPIO
import glob
from replay import Replay, REGISTERS
from ha import HomeAssistant
from panel import Panel, Controller
from reentry import Reentry
import mcc



# Parse command-line arguments.
cli = argparse.ArgumentParser()
cli.add_argument("--host", help="Host address of yaAGC, defaulting to localhost.")
cli.add_argument("--port", help="Port for yaAGC, defaulting to 19798.", type=int)
cli.add_argument("--slow", help="For use on really slow host systems.")
cli.add_argument("--idle-minutes", help="Minutes without a key press until the clock returns, 0 = never. Default 10.", type=float, default=10)
cli.add_argument("--ha", help="Settings for the Home Assistant values on the clock.",
                 default="/home/pi/.config/dsky/ha.json")
cli.add_argument("--replay-speed", help="Replay speed, 1 = real time.", type=float, default=1)
cli.add_argument("--mission-time", help="Show the mission time in the landing replay instead of the time since its start.",
                 action="store_true")
cli.add_argument("--audio", help="ALSA device for the sound of the replay, none = silent.",
                 default="plughw:CARD=UACDemoV10")
cli.add_argument("--dsi", help="Second display is a DSI screen (mcc_dsi.py) instead of the Nextion.", action="store_true")
args = cli.parse_args()

# Reset the raspberry pi pico, after boot it won't start correctly

#GPIO.setmode(GPIO.BCM)            # choose BCM or BOARD  
#GPIO.setup(25, GPIO.OUT) # set a port/pin as an output   
#GPIO.output(25, 0)       # set port/pin value to 0/GPIO.LOW/False  
#time.sleep(0.2)
#GPIO.output(25, 1)       # set port/pin value to 1/GPIO.HIGH/True  
#time.sleep(0.2)
#GPIO.output(25, 0)       # set port/pin value to 0/GPIO.LOW/False  
#time.sleep(0.2)


# initialize the Status Indicator Panel with the Neopixels
# NeoPixels must be connected to D10, D12, D18 or D21 to work.
board.D18
pixel_pin = board.D18
# The number of NeoPixels
num_pixels = 14
ORDER = neopixel.GRB

pixels = neopixel.NeoPixel(
    pixel_pin, num_pixels, brightness=0.4, auto_write=True, pixel_order=ORDER
)

# name the Neopixels after the function on the indicator Panel
p_uplink_acty = 13
p_no_att = 12
p_stby = 11
p_key_rel = 10
p_opr_err = 9
p_position = 8
p_clk = 7
p_temp = 6
p_gimbal_lock = 5
p_prog = 4
p_restart = 3
p_tracker = 2
p_alt = 1
p_vel = 0


# define some colors for the Indicator Panel
yellow = (100, 70, 0)
red  = (160, 0, 0)
green =  (0, 100, 0)
white = (100, 70, 70)
black = (0, 0, 0)

ser = serial.Serial( port='/dev/ttyS0',baudrate = 9600,timeout=0.1)
ser.close()
k=struct.pack('B', 0xff)
eof = "\xff\xff\xff"
nextion_sleep = 0.05
def nextion(command, arg):
        progstring = ''
        progstring = command+'.txt="'+arg+'"'
        #k = struct.pack('B', progstring)
        #print("command string: ",command,  progstring)
        ser.open()
        ser.write(progstring.encode())
        ser.write(b'\xff\xff\xff')
        ser.close()

def nextion_dim(arg):
        progstring = ''
        progstring = 'dim='+str(arg)
        #k = struct.pack('B', progstring)
        #print("command string: ",command,  progstring)
        ser.open()
        ser.write(progstring.encode())
        ser.write(b'\xff\xff\xff')
        ser.close()

# The color of everything that glows on the EL display: red, green, blue, 0 to 255.
EL_COLOR = (0, 212, 88)
# the same as the number the Nextion wants
EL_565 = (EL_COLOR[0] >> 3) << 11 | (EL_COLOR[1] >> 2) << 5 | EL_COLOR[2] >> 3

def nextion_command(command):
        ser.open()
        ser.write(command.encode() + b'\xff\xff\xff')
        ser.close()

# The project in the display is yellow green. These settings last until it is
# switched off, so they are sent at each start.
def nextion_colors():
        digits = ["PROG1", "PROG2", "VERB1", "VERB2", "NOUN1", "NOUN2"]
        digits += ["R%d_%d" % (r, i) for r in (1, 2, 3) for i in range(1, 7)]
        # the timer which makes VERB and NOUN blink has its own variables
        for name in ("font_green.val", "font_color.val"):
                nextion_command("%s=%d" % (name, EL_565))
                sleep(0.02)
        for name in digits + ["j0", "j1", "j2"]:
                nextion_command("%s.pco=%d" % (name, EL_565))
                sleep(0.02)
        # the signs PROG, VERB and NOUN
        for name in ("t24", "t25", "t26"):
                nextion_command("%s.bco=%d" % (name, EL_565))
                sleep(0.02)

# The pictures in the display (p0) are yellow green, so the lit sign is drawn.
def nextion_compacty(status):
        if status == "0":
                nextion_command("fill 3,7,100,93,0")
        elif status == "1":
                nextion_command('xstr 3,7,100,93,2,0,%d,1,1,1,"COMP\\rACTY"' % EL_565)

def nextion_vn_blink(status):
        if status == 0:
                ser.open()
                ser.write(b"vn_blink_true.val=0")
                ser.write(b'\xff\xff\xff')
                ser.close()
        elif status == 1:
                ser.open()
                ser.write(b"vn_blink_true.val=1")
                ser.write(b'\xff\xff\xff')
                ser.close()
#nextion("R1_1", "-")

#nextion_compacty("0")
#sleep(0.2)
#nextion_compacty("1")
#sleep(0.2)nextio_sleep
#nextion_compacty("0")

def nextion_clearscreen():
    nextion_compacty("0")
    sleep(nextion_sleep)
    nextion("VERB1", " ")
    sleep(nextion_sleep)
    nextion("VERB2", " ")
    sleep(nextion_sleep)
    nextion("NOUN1", " ")
    sleep(nextion_sleep)
    nextion("NOUN2", " ")
    sleep(nextion_sleep)
    nextion("PROG1", " ")
    sleep(nextion_sleep)
    nextion("PROG2", " ")
    sleep(nextion_sleep)
    nextion("R1_1", " ")
    sleep(nextion_sleep)
    nextion("R1_2", " ")
    sleep(nextion_sleep)
    nextion("R1_3", " ")
    sleep(nextion_sleep)
    nextion("R1_4", " ")
    sleep(nextion_sleep)
    nextion("R1_5", " ")
    sleep(nextion_sleep)
    nextion("R1_6", " ")
    sleep(nextion_sleep)
    
    nextion("R2_1", " ")
    sleep(nextion_sleep)
    nextion("R2_2", " ")
    sleep(nextion_sleep)
    nextion("R2_3", " ")
    sleep(nextion_sleep)
    nextion("R2_4", " ")
    sleep(nextion_sleep)
    nextion("R2_5", " ")
    sleep(nextion_sleep)
    nextion("R2_6", " ")
    sleep(nextion_sleep)
    
    nextion("R3_1", " ")
    sleep(nextion_sleep)
    nextion("R3_2", " ")
    sleep(nextion_sleep)
    nextion("R3_3", " ")
    sleep(nextion_sleep)
    nextion("R3_4", " ")
    sleep(nextion_sleep)
    nextion("R3_5", " ")
    sleep(nextion_sleep)
    nextion("R3_6", " ")
    sleep(nextion_sleep)


def nextion_testscreen():
    sleep(nextion_sleep)
    nextion("VERB1", "8")
    sleep(nextion_sleep)
    nextion("VERB2", "8")
    sleep(nextion_sleep)
    nextion("NOUN1", "8")
    sleep(nextion_sleep)
    nextion("NOUN2", "8")
    sleep(nextion_sleep)
    nextion("PROG1", "8")
    sleep(nextion_sleep)
    nextion("PROG2", "8")
    sleep(nextion_sleep)
    nextion("R1_1", "+")
    sleep(nextion_sleep)
    nextion("R1_2", "8")
    sleep(nextion_sleep)
    nextion("R1_3", "8")
    sleep(nextion_sleep)
    nextion("R1_4", "8")
    sleep(nextion_sleep)
    nextion("R1_5", "8")
    sleep(nextion_sleep)
    nextion("R1_6", "8")
    sleep(nextion_sleep)
    
    nextion("R2_1", "+")
    sleep(nextion_sleep)
    nextion("R2_2", "8")
    sleep(nextion_sleep)
    nextion("R2_3", "8")
    sleep(nextion_sleep)
    nextion("R2_4", "8")
    sleep(nextion_sleep)
    nextion("R2_5", "8")
    sleep(nextion_sleep)
    nextion("R2_6", "8")
    sleep(nextion_sleep)
    
    nextion("R3_1", "+")
    sleep(nextion_sleep)
    nextion("R3_2", "8")
    sleep(nextion_sleep)
    nextion("R3_3", "8")
    sleep(nextion_sleep)
    nextion("R3_4", "8")
    sleep(nextion_sleep)
    nextion("R3_5", "8")
    sleep(nextion_sleep)
    nextion("R3_6", "8")
    sleep(nextion_sleep)

print("Display will be dimmned")
nextion_dim(20)
sleep(0.1)
nextion_colors()

print("Display will be tested")
nextion_testscreen()
sleep(0.1)
print("Display will be cleared")
nextion_clearscreen()

# IDLE at start, show time
# set variable to check if a key has been pressed, if yes, stop the idle clock process and start behaving like a proper DSKY
keypressed = 0
# should the idle clock run? On Program Start and until a key has been pressed
idleclock = 1

idleclock_hour = "00"
idleclock_hour_old = "00"
idleclock_minute = "00"
idleclock_minute_old = "00"
idleclock_second = "00"
idleclock_second_old = "00"
temp_minute = "00"
temp_minute_old = "00"
temp_minute_ntp = "00"
temp_minute_old_ntp = "00"

#print (f'keypressed {keypressed} {type(keypressed)} idleclock {idleclock} {type(idleclock)}')

vnFlashing = False

# Responsiveness settings.
if args.slow:
    PULSE = 0.25
    lampDeadtime = 0.25
else:
    PULSE = 0.05
    lampDeadtime = 0.1

# Characteristics of the host and port being used for yaAGC communications.  
if args.host:
    TCP_IP = args.host
else:
    TCP_IP = 'localhost'
if args.port:
    TCP_PORT = args.port
else:
    TCP_PORT = 19797

###################################################################################
# Some utilities I happen to use in my sample hardware abstraction functions, but
# not of value outside of that, unless you happen to be implementing DSKY functionality
# in a similar way.

# Given a 3-tuple (channel,value,mask), creates packet data and sends it to yaAGC.
def packetize(tuple):
    outputBuffer = bytearray(4)
    # First, create and output the mask command.
    outputBuffer[0] = 0x20 | ((tuple[0] >> 3) & 0x0F)
    outputBuffer[1] = 0x40 | ((tuple[0] << 3) & 0x38) | ((tuple[2] >> 12) & 0x07)
    outputBuffer[2] = 0x80 | ((tuple[2] >> 6) & 0x3F)
    outputBuffer[3] = 0xC0 | (tuple[2] & 0x3F)
    s.send(outputBuffer)
    # Now, the actual data for the channel.
    outputBuffer[0] = 0x00 | ((tuple[0] >> 3) & 0x0F)
    outputBuffer[1] = 0x40 | ((tuple[0] << 3) & 0x38) | ((tuple[1] >> 12) & 0x07)
    outputBuffer[2] = 0x80 | ((tuple[1] >> 6) & 0x3F)
    outputBuffer[3] = 0xC0 | (tuple[1] & 0x3F)
    s.send(outputBuffer)

# This particular function parses various keystrokes, like '0' or 'V' and creates
# packets as if they were DSKY keypresses.  It should be called occasionally as
# parseDskyKey(0) if there are no keystrokes, in order to make sure that the PRO
# key gets released.  

# The return value of this function is
# a list ([...]), of which each element is a 3-tuple consisting of an AGC channel
# number, a value for that channel, and a bitmask that tells which bit-positions
# of the value are valid.  The returned list can be empty.  For example, a
# return value of 
#	[ ( 0o15, 0o31, 0o37 ) ]
# would indicate that the lowest 5 bits of channel 15 (octal) were valid, and that
# the value of those bits were 11001 (binary), which collectively indicate that
# the KEY REL key on a DSKY is pressed.
resetCount = 0
def parseDskyKey(ch):
    global resetCount
    if ch == 'R':
        resetCount += 1
        if resetCount >= 5:
            resetCount = 0
            return ""
    elif ch != "":
        resetCount = 0
    returnValue = []
    if ch == '0':
        returnValue.append( (0o15, 0o20, 0o37) )
    elif ch == '1':
        returnValue.append( (0o15, 0o1, 0o37) )
    elif ch == '2':
            returnValue.append( (0o15, 0o2, 0o37) )
    elif ch == '3':
            returnValue.append( (0o15, 0o3, 0o37) )
    elif ch == '4':
            returnValue.append( (0o15, 0o4, 0o37) )
    elif ch == '5':
            returnValue.append( (0o15, 0o5, 0o37) )
    elif ch == '6':
            returnValue.append( (0o15, 0o6, 0o37) )
    elif ch == '7':
            returnValue.append( (0o15, 0o7, 0o37) )
    elif ch == '8':
            returnValue.append( (0o15, 0o10, 0o37) )
    elif ch == '9':
            returnValue.append( (0o15, 0o11, 0o37) )
    elif ch == '+':
            returnValue.append( (0o15, 0o32, 0o37) )
    elif ch == '-':
            returnValue.append( (0o15, 0o33, 0o37) )
    elif ch == 'V':
            returnValue.append( (0o15, 0o21, 0o37) )
    elif ch == 'N':
            returnValue.append( (0o15, 0o37, 0o37) )
    elif ch == 'R':
            returnValue.append( (0o15, 0o22, 0o37) )
    elif ch == 'C':
            returnValue.append( (0o15, 0o36, 0o37) )
    elif ch == 'P':
            returnValue.append( (0o32, 0o00000, 0o20000) )
    elif ch == 'p' or ch == 'PR':
            returnValue.append( (0o32, 0o20000, 0o20000) )
    elif ch == 'K':
            returnValue.append( (0o15, 0o31, 0o37) )
    elif ch == 'E':
        returnValue.append( (0o15, 0o34, 0o37) )
    return returnValue	

# This function turns keyboard echo on or off.
def echoOn(control):
    fd = sys.stdin.fileno()
    new = termios.tcgetattr(fd)
    if control:
        print("Keyboard echo on")
        new[3] |= termios.ECHO
    else:
        print("Keyboard echo off")
        new[3] &= ~termios.ECHO
    termios.tcsetattr(fd, termios.TCSANOW, new)
echoOn(False)

# This function is a non-blocking read of a single character from the
# keyboard.  Returns either the key value (such as '0' or 'V'), or else
# the value "" if no key was pressed.  Note:  fakes a "key" 
# 'PR' 0.75 seconds after a key 'p' or 'P'.  This is in lieu of PRO
# press and release events.  Is is possible to get keypress and release
# events or other equivalent data from the Python "keyboard" module, but
# I didn't know about it at first, and am too lazy to go back and add
# that support.
pressedPRO = False
timePRO = 0
lastKeyTime = time.time()
def get_char_keyboard_nonblock():
    global pressedPRO, timePRO, keypressed, lastKeyTime
    fd = sys.stdin.fileno()
    oldterm = termios.tcgetattr(fd)
    newattr = termios.tcgetattr(fd)
    newattr[3] = newattr[3] & ~termios.ICANON & ~termios.ECHO
    termios.tcsetattr(fd, termios.TCSANOW, newattr)
    oldflags = fcntl.fcntl(fd, fcntl.F_GETFL)
    fcntl.fcntl(fd, fcntl.F_SETFL, oldflags | os.O_NONBLOCK)
    c = ""
    try:
            c = sys.stdin.read(1)
    except IOError: pass
    termios.tcsetattr(fd, termios.TCSAFLUSH, oldterm)
    fcntl.fcntl(fd, fcntl.F_SETFL, oldflags)
    if c == 'p' or c == 'P':
        pressedPRO = True
        timePRO = time.time()
    if c == "" and pressedPRO and time.time() > timePRO + 0.75:
        pressedPRO = False
        c = 'PR'
    if c != "":
        keypressed = 1
        lastKeyTime = time.time()
    return c

# The following dictionary gives, for each indicator lamp:
#	Whether or not it is currently lit.
# This information isn't actually used for anything, but can be useful in a 
# specific hardware model as a way to know which lamp statuses have changed.
lampStatuses = {
    "UPLINK ACTY" : { "isLit" : False },
    "TEMP" : { "isLit" : False },
    "NO ATT" : { "isLit" : False },
    "GIMBAL LOCK" : { "isLit" : False },
    "DSKY STANDBY" : { "isLit" : False },
    "PROG" : { "isLit" : False },
    "KEY REL" : { "isLit" : False },
    "RESTART" : { "isLit" : False },
    "OPR ERR" : { "isLit" : False },
    "TRACKER" : { "isLit" : False },
    "PRIO DSP" : { "isLit" : False },
    "ALT" : { "isLit" : False },
    "NO DAP" : { "isLit" : False },
    "VEL" : { "isLit" : False }
}
# For modifying the lampStatuses[] array.
def updateLampStatuses(key, value):
    global lampStatuses
    if key in lampStatuses:
        lampStatuses[key]["isLit"] = value

# Converts a 5-bit code in channel 010 to " ", "0", ..., "9".
def codeToString(code):
    if code == 0:
        return " "
    elif code == 21:
        return "0"
    elif code == 3:
        return "1"
    elif code == 25:
        return "2"
    elif code == 27:
        return "3"
    elif code == 15:
        return "4"
    elif code == 30:
        return "5"
    elif code == 28:
        return "6"
    elif code == 19:
        return "7"
    elif code == 29:
        return "8"
    elif code == 31:
        return "9"
    return "?"

###################################################################################
# Hardware abstraction / User-defined functions.  Also, any other platform-specific
# initialization.

# This function is automatically called periodically by the event loop to check for 
# conditions that will result in sending messages to yaAGC that are interpreted
# as changes to bits on its input channels.  For test purposes, it simply polls the
# keyboard, and interprets various keystrokes as DSKY keys if present.  The return
# value is supposed to be a list of 3-tuples of the form
#	[ (channel0,value0,mask0), (channel1,value1,mask1), ...]
# and may be en empty list.  
def inputsForAGC():
    ch = get_char_keyboard_nonblock()
    #print(f'Key pressed      : {ch}')
    ch = ch.upper()
    #print(f'Key pressed upper: {ch}')
    if ch == '_':
        ch = '-'
    elif ch == '=':
        ch = '+'
    else:
        returnValue = parseDskyKey(ch)
        #print(f'Key returnValue  : {returnValue}')
    if len(returnValue) > 0:
            print(f'Sending to yaAGC non-Oct: {returnValue[0][1]} mask  {returnValue[0][2]} -> channel {returnValue[0][0]}')
            print("Sending to yaAGC     Oct: " + oct(returnValue[0][1]) + "(mask " + oct(returnValue[0][2]) + ") -> channel " + oct(returnValue[0][0]))
    return returnValue

def updateLamps():
    # If there were actual hardware, this is where you could use
    # lampStatus[] to control the lamps.
    return
updateLamps()

# This function is called by the event loop only when yaAGC has written
# to an output channel.  The function should do whatever it is that needs to be done
# with this output data, which is not processed additionally in any way by the 
# generic portion of the program. As a test, I simply display the outputs for 
# those channels relevant to the DSKY.
last10 = 1234567
last11 = 1234567
last13 = 1234567
last163 = 1234567
plusMinusState1 = 0
plusMinusState2 = 0
plusMinusState3 = 0
# What the AGC currently wants to show. It is kept up to date in clock mode too,
# so it can be restored when a key brings the DSKY back from the clock.
agcTexts = {}
agcLamps = {}
agcCompActy = "0"
agcVnBlink = 0

def agcVisible():
    return idleclock == 2

def agcText(field, text):
    agcTexts[field] = text
    if agcVisible():
        nextion(field, text)

def agcLamp(lamp, color):
    agcLamps[lamp] = color
    if agcVisible():
        pixels[lamp] = color

def agcSetCompActy(status):
    global agcCompActy
    agcCompActy = status
    if agcVisible():
        nextion_compacty(status)

def agcSetVnBlink(status):
    global agcVnBlink
    agcVnBlink = status
    if agcVisible():
        nextion_vn_blink(status)

def agcRestore():
    for field, text in agcTexts.items():
        nextion(field, text)
        sleep(nextion_sleep)
    for lamp, color in agcLamps.items():
        pixels[lamp] = color
    nextion_compacty(agcCompActy)
    nextion_vn_blink(agcVnBlink)

# Bit 0 of state is the plus relay, bit 1 the minus relay.
def agcSign(field, state):
    if state & 1:
        agcText(field, "+")
    elif state & 2:
        agcText(field, "-")
    else:
        agcText(field, " ")

def outputFromAGC(channel, value):
    # These lastNN values are just used to cut down on the number of messages printed,
    # when the same value is output over and over again to the same channel, because
    # that makes debugging harder.  
    global last10, last11, last13, last163, plusMinusState1, plusMinusState2, plusMinusState3, vnFlashing
    if (channel == 0o13):
        value &= 0o3000
    if (channel == 0o10 and value != last10) or (channel == 0o11 and value != last11) or (channel == 0o13 and value != last13) or (channel == 0o163 and value != last163):
        if channel == 0o10:
            last10 = value
            aaaa = (value >> 11) & 0x0F
            b = (value >> 10) & 0x01
            ccccc = (value >> 5) & 0x1F
            ddddd = value & 0x1F
            if aaaa != 12:
                sc = codeToString(ccccc)
                sd = codeToString(ddddd)
            if aaaa == 11:
                print(sc + " -> M1   " + sd + " -> M2")
                agcText("PROG1", sc)
                agcText("PROG2", sd)
            elif aaaa == 10:
                print(sc + " -> V1   " + sd + " -> V2")
                agcText("VERB1", sc)
                agcText("VERB2", sd)
            elif aaaa == 9:
                print(sc + " -> N1   " + sd + " -> N2")
                agcText("NOUN1", sc)
                agcText("NOUN2", sd)
            elif aaaa == 8:
                print("          " + sd + " -> 11")
                agcText("R1_2", sd)
            elif aaaa == 7:
                plusMinus = "  "
                if b != 0:
                    plusMinus = "1+"
                    plusMinusState1 |= 1
                else:
                    plusMinusState1 &= ~1
                # 
                agcSign("R1_1", plusMinusState1)
                print(sc + " -> 12   " + sd + " -> 13   " + plusMinus  + str(plusMinusState1))
                agcText("R1_3", sc)
                agcText("R1_4", sd)
            elif aaaa == 6:
                plusMinus = "  "
                if b != 0:
                    plusMinus = "1-"
                    plusMinusState1 |= 2
                else:
                    plusMinusState1 &= ~2

                agcSign("R1_1", plusMinusState1)
                print(sc + " -> 14   " + sd + " -> 15   " + plusMinus + str(plusMinusState1))
                agcText("R1_5", sc)
                agcText("R1_6", sd)
            elif aaaa == 5:
                plusMinus = "  "
                if b != 0:
                    plusMinus = "2+"
                    plusMinusState2 |= 1
                else:
                    plusMinusState2 &= ~1
                agcSign("R2_1", plusMinusState2)
                print(sc + " -> 21   " + sd + " -> 22   " + plusMinus + str(plusMinusState2))
                agcText("R2_2", sc)
                agcText("R2_3", sd)
            elif aaaa == 4:
                plusMinus = "  "
                if b != 0:
                    plusMinus = "2-"
                    plusMinusState2 |= 2
                else:
                    plusMinusState2 &= ~2
                agcSign("R2_1", plusMinusState2)
                print(sc + " -> 23   " + sd + " -> 24   " + plusMinus + str(plusMinusState2))
                agcText("R2_4", sc)
                agcText("R2_5", sd)
            elif aaaa == 3:
                print(sc + " -> 25   " + sd + " -> 31")
                agcText("R2_6", sc)
                agcText("R3_2", sd)
            elif aaaa == 2:
                plusMinus = "  "
                if b != 0:
                    plusMinus = "3+"
                    plusMinusState3 |= 1
                else:
                    plusMinusState3 &= ~1
                agcSign("R3_1", plusMinusState3)
                print(sc + " -> 32   " + sd + " -> 33   " + plusMinus + str(plusMinusState3))
                agcText("R3_3", sc)
                agcText("R3_4", sd)
            elif aaaa == 1:
                plusMinus = "  "
                if b != 0:
                    plusMinus = "3-"
                    plusMinusState3 |= 2
                    
                else:
                    plusMinusState3 &= ~2
                    
                agcSign("R3_1", plusMinusState3)
                print(sc + " -> 34   " + sd + " -> 35   " + plusMinus + str(plusMinusState3))
                agcText("R3_5", sc)
                agcText("R3_6", sd)
            elif aaaa == 12:
                vel = "VEL OFF         "
                if (value & 0x04) != 0:
                    vel = "VEL ON          "
                    updateLampStatuses("VEL", True)
                    agcLamp(p_vel, yellow)
                else:
                    updateLampStatuses("VEL", False)
                    agcLamp(p_vel, black)
                noAtt = "NO ATT OFF      "
                if (value & 0x08) != 0:
                    noAtt = "NO ATT ON       "
                    updateLampStatuses("NO ATT", True)
                    agcLamp(p_no_att, white)
                else:
                    updateLampStatuses("NO ATT", False)
                    agcLamp(p_no_att, black)
                alt = "ALT OFF         "
                if (value & 0x10) != 0:
                    alt = "ALT ON          "
                    updateLampStatuses("ALT", True)
                    agcLamp(p_alt, yellow)
                else:
                    updateLampStatuses("ALT", False)
                    agcLamp(p_alt, black)
                gimbalLock = "GIMBAL LOCK OFF "
                if (value & 0x20) != 0:
                    gimbalLock = "GIMBAL LOCK ON  "
                    updateLampStatuses("GIMBAL LOCK", True)
                    agcLamp(p_gimbal_lock, yellow)
                else:
                    updateLampStatuses("GIMBAL LOCK", False)
                    agcLamp(p_gimbal_lock, black)
                tracker = "TRACKER OFF     "
                if (value & 0x80) != 0:
                    tracker = "TRACKER ON      "
                    updateLampStatuses("TRACKER", True)
                    agcLamp(p_tracker, yellow)
                else:
                    updateLampStatuses("TRACKER", False)
                    agcLamp(p_tracker, black)
                prog = "PROG OFF        "
                if (value & 0x100) != 0:
                    prog = "PROG ON         "
                    updateLampStatuses("PROG", True)
                    agcLamp(p_prog, yellow)
                else:
                    updateLampStatuses("PROG", False)
                    agcLamp(p_prog, black)
                #print(vel + "   " + noAtt + "   " + alt + "   " + gimbalLock + "   " + tracker + "   " + prog)
                updateLamps()
        elif channel == 0o11:
            last11 = value
            compActy = "COMP ACTY OFF   "
            agcSetCompActy("0")
            if (value & 0x02) != 0:
                compActy = "COMP ACTY ON    "
                agcSetCompActy("1")
            uplinkActy = "UPLINK ACTY OFF "
            agcLamp(p_uplink_acty, black)
            if (value & 0x04) != 0:
                uplinkActy = "UPLINK ACTY ON  "
                updateLampStatuses("UPLINK ACTY", True)
                agcLamp(p_uplink_acty, white)
                #nextion_compacty("1")
            else:
                updateLampStatuses("UPLINK ACTY", False)
                #nextion_compacty("0")
                agcLamp(p_uplink_acty, black)
            flashing = "V/N NO FLASH    "
            if (value & 0x20) != 0:
                if not vnFlashing:
                    vnFlashing = True
                    flashing = "V/N FLASH       "
                    #pixels[p_clk] = white
                    agcSetVnBlink(1)
            else:
                if vnFlashing != False:
                    vnFlashing = False
                    #pixels[p_clk] = black
                    agcSetVnBlink(0)
            #print(compActy + "   " + uplinkActy + "   " + "   " + flashing)
            updateLamps()
        elif channel == 0o13:
            last13 = value
            test = "DSKY TEST       "
            if (value & 0x200) == 0:
                test = "DSKY NO TEST    "
            print(test)
            updateLamps()
        elif channel == 0o163:
            last163 = value
            if (value & 0x08) != 0:
                temp = "TEMP ON         "
                updateLampStatuses("TEMP", True)
                agcLamp(p_temp, yellow)
            else:
                temp = "TEMP OFF        "
                updateLampStatuses("TEMP", False)
                agcLamp(p_temp, black)
            if (value & 0o400) != 0:
                standby = "DSKY STANDBY ON "
                updateLampStatuses("DSKY STANDBY", True)
                agcLamp(p_stby, white)
            else:
                standby = "DSKY STANDBY OFF"
                updateLampStatuses("DSKY STANDBY", False)
                agcLamp(p_stby, black)
            if (value & 0o20) != 0:
                keyRel = "KEY REL ON      "
                updateLampStatuses("KEY REL", True)
                agcLamp(p_key_rel, white)
            else:
                keyRel = "KEY REL OFF     "
                updateLampStatuses("KEY REL", False)
                agcLamp(p_key_rel, black)
            if (value & 0o100) != 0:
                oprErr = "OPR ERR FLASH   "
                updateLampStatuses("OPR ERR", True)
                agcLamp(p_opr_err, white)
            else:
                oprErr = "OPR ERR OFF     "
                updateLampStatuses("OPR ERR", False)
                agcLamp(p_opr_err, black)
            if (value & 0o200) != 0:
                restart = "RESTART ON    "
                updateLampStatuses("RESTART", True)
                agcLamp(p_restart, yellow)
            else:
                restart = "RESTART OFF     "
                updateLampStatuses("RESTART", False)
                agcLamp(p_restart, black)
            #print(temp + "   " + standby + "   " + keyRel + "   " + oprErr + "   " + restart)
        else:
            print("Received from yaAGC: " + oct(value) + " -> channel " + oct(channel))
    return

###################################################################################
# Generic initialization (TCP socket setup).  Has no target-specific code, and 
# shouldn't need to be modified unless there are bugs.

s = None
lastConnectTry = 0

# Tries once per second to reach yaAGC. Returns True when connected.
def connectToAGC():
    global s, lastConnectTry
    if s is not None:
        return True
    if time.time() < lastConnectTry + 1:
        return False
    lastConnectTry = time.time()
    try:
        s = socket.create_connection((TCP_IP, TCP_PORT), timeout=1)
        s.setblocking(False)
    except OSError as msg:
        s = None
        print("Could not connect to yaAGC (" + TCP_IP + ":" + str(TCP_PORT) + "), retrying: " + str(msg))
        return False
    print("Connected to yaAGC (" + TCP_IP + ":" + str(TCP_PORT) + ")")
    return True

def disconnectAGC():
    global s
    print("Lost connection to yaAGC")
    s.close()
    s = None

###################################################################################
# Event loop.  Just check periodically for output from yaAGC (in which case the
# user-defined callback function outputFromAGC is executed) or data in the 
# user-defined function inputsForAGC (in which case a message is sent to yaAGC).
# But this section has no target-specific code, and shouldn't need to be modified
# unless there are bugs.
old_week = "00"
old_year = "0000"
old_month = "00"
old_day = "00"
old_hour = "00"
old_minute = "00"
old_second = "00"
old_millisecond = "0"
old_millisecond2 = "0"
# Values from Home Assistant take the place of the clock for a few seconds.
homeAssistant = HomeAssistant(args.ha)
shownPage = None

def showPage(page):
    global shownPage, old_year, old_month, old_day, old_hour, old_minute, old_second, old_millisecond, old_millisecond2
    if page == shownPage:
        return
    if page is None:
        for field in REGISTERS:
            nextion(field, " ")
        pixels[p_uplink_acty] = black
        # draw date and time again
        old_year = old_month = old_day = old_hour = old_minute = old_second = ""
        old_millisecond = old_millisecond2 = ""
    else:
        number, registers = page
        pixels[p_uplink_acty] = white
        for field, char in zip(("VERB1", "VERB2", "NOUN1", "NOUN2"), "16%02d" % number):
            nextion(field, char)
        for field, char in zip(REGISTERS, registers):
            nextion(field, char)
    shownPage = page

# In clock mode the second display shows the lamps. PRO shows the clock and
# the values of the house there, KEY REL the lamps again. Any other key ends the clock mode.
showHouse = False

# CLR five times in a row, each within SHUTDOWN_PAUSE seconds after the last
# one, shuts the Raspberry Pi down.
SHUTDOWN_PAUSE = 3
clearCount = 0
lastClear = 0

def clockKey():
    global showHouse, keypressed, pressedPRO, clearCount, lastClear
    key = get_char_keyboard_nonblock().upper()
    if key == "C":
        keypressed = 0
        clearCount = clearCount + 1 if time.time() < lastClear + SHUTDOWN_PAUSE else 1
        lastClear = time.time()
        if clearCount >= 5:
            clearCount = 0
            shutdown()
        return
    if key not in ("", "PR"):
        clearCount = 0
    if key in ("P", "K"):
        showHouse = key == "P"
        keypressed = 0
        pressedPRO = False
    elif key in REPLAYS:
        global replayKey
        if startReplay(REPLAYS[key]):
            replayKey = key
    elif key == REENTRY_KEY:
        startReentry()

# The displays and LEDs keep their power after the shutdown, so they are made dark.
def shutdown():
    print("CLR pressed five times, shutting down")
    pixels.fill(black)
    nextion_vn_blink(0)
    nextion_clearscreen()
    nextion_dim(0)
    try:
        failed = subprocess.call(["shutdown", "-h", "now"]) != 0
    except OSError as msg:
        print(msg)
        failed = True
    if not failed:
        if args.dsi:
            for path in glob.glob("/sys/class/backlight/*/brightness"):
                try:
                    with open(path, "w") as f:
                        f.write("0")
                except OSError:
                    pass
        # the system ends this program
        time.sleep(60)
    print("Still running, back to the clock")
    nextion_dim(20)
    returnToClock()

def clock():
    global shownPage, keypressed, idleclock, old_week, old_year, old_month, old_day, old_hour, old_minute, old_second, old_millisecond, old_millisecond2
    if keypressed == 0 and idleclock == 1:
        #print (f'keypressed {keypressed} {type(keypressed)} idleclock {idleclock} {type(idleclock)}')
        now = datetime.now() # current date and time
        week = now.strftime("%V")
        if (old_week != week):
            nextion("PROG1", week[0])
            nextion("PROG2", week[1])
            old_week = week
        showPage(homeAssistant.page(time.time()))
        if shownPage is not None:
            clockKey()
            time.sleep(0.1)
            return
        year = now.strftime("%Y")
        if (old_year != year):
            nextion("VERB1", year[0])
            nextion("VERB2", year[1])
            nextion("NOUN1", year[2])
            nextion("NOUN2", year[3])
            old_year = year
            #print(f'year: {year} {type(year)} {old_year} {type(old_year)} ')
        month = now.strftime("%m")
        if (old_month != month):
            nextion("R1_5", month[0])
            nextion("R1_6", month[1])
            old_month = month
            #print(f'month: {month} {type(month)} {old_month} {type(old_month)} ')

        day = now.strftime("%d")
        if (old_day != day):
            nextion("R1_2", day[0])
            nextion("R1_3", day[1])
            old_day = day
            #print(f'day: {day} {type(day)} {old_day} {type(old_day)} ')
        
        hour = now.strftime("%H")        
        if (old_hour != hour):
            nextion("R2_2", hour[0])
            nextion("R2_3", hour[1])
            old_hour = hour
            #print(f'hour: {hour} {type(hour)} {old_hour} {type(old_hour)} ')
        
        minute = now.strftime("%M")
        if (old_minute != minute):
            nextion("R2_5", minute[0])
            nextion("R2_6", minute[1])
            old_minute = minute
            #print(f'minute: {minute} {type(minute)} {old_minute} {type(old_minute)} ')
        
        second = now.strftime("%S")
        if (old_second != second):
            nextion("R3_2", second[0])
            nextion("R3_3", second[1])
            old_second = second
            #print(f'second: {second} {type(second)} {old_second} {type(old_second)} ')
        
        millisecond = now.strftime("%f")
        #print(f'millisecond0 millisecond1 {millisecond[0]} {millisecond[1]}')
        if (old_millisecond != millisecond[0]):
            nextion("R3_5", millisecond[0])
            old_millisecond = millisecond[0]

        if (old_millisecond2 != millisecond[1]):
            nextion("R3_6", millisecond[1])
            old_millisecond2 = millisecond[1]


        clockKey()
        time.sleep(0.1)
        #ser.open()
        #hexData= ser.read(20).hex()
        #if (hexData != ""):
        #    print(f' hexdata {hexData}')
        #ser.close()
        #hexData = ""

    elif keypressed == 1 and idleclock == 1:
        print (f'keypressed {keypressed} {type(keypressed)} idleclock {idleclock} {type(idleclock)}')
        print("Display will be cleared")
        pixels[p_stby] = black
        pixels[p_uplink_acty] = black
        shownPage = None
        nextion_clearscreen()
        get_char_keyboard_nonblock()
        pixels[p_key_rel] = black
        idleclock = 2

# Leave AGC mode and show the clock again.
def returnToClock():
    global keypressed, idleclock, pressedPRO, showHouse
    showHouse = panelHouse
    global old_week, old_year, old_month, old_day, old_hour, old_minute, old_second, old_millisecond, old_millisecond2
    global temp_minute_old, temp_minute_old_ntp
    keypressed = 0
    idleclock = 1
    pressedPRO = False
    # forget what was drawn last, so that everything is drawn again
    old_week = old_year = old_month = old_day = old_hour = old_minute = old_second = ""
    old_millisecond = old_millisecond2 = ""
    temp_minute_old = temp_minute_old_ntp = "--"
    pixels.fill(black)
    nextion_vn_blink(0)
    nextion_clearscreen()

# The replay of a mission. idleclock == 3 while it runs.
replay = None
replayStart = 0
replaySound = None
replayKey = None
soundOn = True
# where the display switch of the panel is, False without a panel
panelHouse = False
replayLamps = {"ALT": p_alt, "VEL": p_vel, "PROG": p_prog, "NO ATT": p_no_att,
               "GIMBAL LOCK": p_gimbal_lock}
# the simulations, by the key which starts them while the clock is shown
REPLAYS = {"1": "apollo11.json", "2": "apollo12.json"}

def stopSound():
    global replaySound
    if replaySound is not None:
        replaySound.terminate()
        replaySound.wait()
        replaySound = None

def startReplay(name):
    global replay, replayStart, replaySound, keypressed, idleclock
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay", name)
        replay = Replay(path, nextion,
                        lambda name, on: pixels.__setitem__(replayLamps[name], (white if name == "NO ATT" else yellow) if on else black),
                        nextion_compacty, nextion_vn_blink)
    except (OSError, ValueError, KeyError) as msg:
        print("Cannot load replay: " + str(msg))
        return
    print("Replay %s started, any key stops it" % name)
    global shownPage
    shownPage = None
    keypressed = 0
    idleclock = 3
    pixels.fill(black)
    nextion_vn_blink(0)
    nextion_clearscreen()
    replayStart = time.time()
    # the recording only fits in real time
    if soundOn and args.audio != "none" and args.replay_speed == 1:
        replaySound = replay.sound(args.audio)
    return True

# The DSKY of the game Reentry, see reentry.py. idleclock == 4 while it is shown.
REENTRY_KEY = "3"
REENTRY_WAIT = 15       # seconds without the game until the clock returns
reentryLamps = {"UPLINK ACTY": (p_uplink_acty, white), "NO ATT": (p_no_att, white),
                "STBY": (p_stby, white), "KEY REL": (p_key_rel, white),
                "OPR ERR": (p_opr_err, white), "TEMP": (p_temp, yellow),
                "GIMBAL LOCK": (p_gimbal_lock, yellow), "PROG": (p_prog, yellow),
                "RESTART": (p_restart, yellow), "TRACKER": (p_tracker, yellow),
                "ALT": (p_alt, yellow), "VEL": (p_vel, yellow)}

def reentryLamp(name, on):
    led, color = reentryLamps[name]
    pixels[led] = color if on else black

reentry = Reentry(nextion, reentryLamp, nextion_compacty, nextion_vn_blink)
reentryStart = 0
reentryResets = 0

def startReentry():
    global shownPage, keypressed, idleclock, reentryStart, reentryResets
    print("Reentry mode, press RSET five times to leave it")
    shownPage = None
    keypressed = 0
    reentryResets = 0
    idleclock = 4
    pixels.fill(black)
    nextion_clearscreen()
    reentry.forget()
    reentryStart = time.time()

# One round of the event loop in Reentry mode
def reentryRound():
    global reentryResets
    key = get_char_keyboard_nonblock().upper()
    if key == "R":
        reentryResets += 1
    elif key not in ("", "PR"):
        reentryResets = 0
    reentry.key(key)
    if reentryResets >= 5 or time.time() > max(reentry.heard, reentryStart) + REENTRY_WAIT:
        print("Reentry mode ended, back to the clock")
        returnToClock()
    elif reentry.connected():
        reentry.draw()

# What the switch panel can do, see panel.py
class PanelActions:
    def start(self, key):
        global replayKey
        stopSound()
        if startReplay(REPLAYS[key]):
            replayKey = key
    def stop(self):
        stopSound()
        returnToClock()
    def running(self):
        return replayKey if idleclock == 3 else None
    def replay(self):
        return replay if idleclock == 3 else None
    def display(self, house):
        global showHouse, panelHouse
        showHouse = panelHouse = house
    def sound(self, on):
        global soundOn, replaySound
        soundOn = on
        if not on:
            stopSound()
        elif idleclock == 3 and replaySound is None and args.audio != "none" and args.replay_speed == 1:
            replaySound = replay.sound(args.audio, time.time() - replayStart)

panelControl = Controller(Panel(), PanelActions())

def gettemperature():
    global temp_minute, temp_minute_old
    now_temp = datetime.now() # current date and time
    temp_minute = now_temp.strftime("%M")
    if temp_minute[1] !=  temp_minute_old[1]:
        #print("temp 1 minute check")
        #
        temp_minute_old = temp_minute
        try:
            #f = open("/sys/class/thermal/thermal_zone0/temp", "r")
            #pitemp = f.read()
            f2 = open("/sys/class/thermal/cooling_device0/cur_state", "r")
            pifan = f2.read()
        except:
            print("could not open file")
        pifan0 ='0'
        pifan1 ='1'
        if pifan[0] == pifan1:
            pixels[p_temp] = yellow
        elif pifan[0] == pifan0:
            pixels[p_temp] = black
    #print(f'pifan {pifan} {type(pifan)}')
    #print(f'pitemp {pitemp} {type(pitemp)}')


# https://www.geeksforgeeks.org/python-execute-and-parse-linux-commands/
# https://www.cyberciti.biz/faq/linux-unix-bsd-is-ntp-client-working/
def check_ntp(args = '-c rv'):
    global temp_minute_ntp, temp_minute_old_ntp
    now_temp = datetime.now() # current date and time
    temp_minute_ntp = now_temp.strftime("%M")
    if temp_minute_ntp[1] !=  temp_minute_old_ntp[1]:
        temp_minute_old_ntp = temp_minute_ntp
    
        cmd = 'ntpq'
        temp = subprocess.Popen([cmd, args], stdout = subprocess.PIPE)
        output = str(temp.communicate())
        temp.kill()
        output = output.split('\n')
        output = output[0].split('\\')
        res = []
        for line in output:
            res.append(line)
        #print(res[0])
        sync = []
        sync = res[0].split(' ')
        #print(sync[2])
        sync2 = []
        sync2 = sync[2].split(',')
        #print(sync2[0])
        if sync2[0] == "leap_alarm":
            pixels[p_tracker] = yellow
        elif sync2[0] == "leap_none":
            pixels[p_tracker] = black


# Collects the bytes of one 4-byte packet from yaAGC.
packetSize = 4
inputBuffer = bytearray(packetSize)
leftToRead = packetSize
view = memoryview(inputBuffer)

def resetPacket():
    global view, leftToRead
    view = memoryview(inputBuffer)
    leftToRead = packetSize

# Reads what yaAGC has sent and handles at most one packet.
# Returns True if a packet was completed.
def readFromAGC():
    global view, leftToRead
    # Check for packet data received from yaAGC and process it.
    # While these packets are always exactly 4
    # bytes long, since the socket is non-blocking, any individual read
    # operation may yield less bytes than that, so the buffer may accumulate data
    # over time until it fills.
    try:
        numNewBytes = s.recv_into(view, leftToRead)
    except BlockingIOError:
        return False
    except OSError:
        numNewBytes = 0
    if numNewBytes == 0:
        disconnectAGC()
        resetPacket()
        return False
    view = view[numNewBytes:]
    leftToRead -= numNewBytes
    if leftToRead != 0:
        return False
    # Prepare for next read attempt.
    resetPacket()
    # Parse the packet just read, and call outputFromAGC().
    # Start with a sanity check.
    ok = 1
    if (inputBuffer[0] & 0xF0) != 0x00:
        ok = 0
    elif (inputBuffer[1] & 0xC0) != 0x40:
        ok = 0
    elif (inputBuffer[2] & 0xC0) != 0x80:
        ok = 0
    elif (inputBuffer[3] & 0xC0) != 0xC0:
        ok = 0
    # Packet has the various signatures we expect.
    if ok == 0:
        # Note that, depending on the yaAGC version, it occasionally
        # sends either a 1-byte packet (just 0xFF, older versions)
        # or a 4-byte packet (0xFF 0xFF 0xFF 0xFF, newer versions)
        # just for pinging the client.  These packets hold no
        # data and need to be ignored, but for other corrupted packets
        # we print a message. And try to realign past the corrupted
        # bytes.
        if inputBuffer[0] != 0xff or inputBuffer[1] != 0xff or inputBuffer[2] != 0xff or inputBuffer[2] != 0xff:
            if inputBuffer[0] != 0xff:
                print("Illegal packet: " + hex(inputBuffer[0]) + " " + hex(inputBuffer[1]) + " " + hex(inputBuffer[2]) + " " + hex(inputBuffer[3]))
            for i in range(1,packetSize):
                if (inputBuffer[i] & 0xF0) == 0:
                    j = 0
                    for k in range(i,4):
                        inputBuffer[j] = inputBuffer[k]
                        j += 1
                    view = view[j:]
                    leftToRead = packetSize - j
    else:
        channel = (inputBuffer[0] & 0x0F) << 3
        channel |= (inputBuffer[1] & 0x38) >> 3
        value = (inputBuffer[1] & 0x07) << 12
        value |= (inputBuffer[2] & 0x3F) << 6
        value |= (inputBuffer[3] & 0x3F)
        outputFromAGC(channel, value)
    return True

# The second display, in the style of Mission Control. It follows what the DSKY does.
if args.dsi:
    import mcc_dsi
    missionControl = mcc_dsi.MissionControl()
else:
    missionControl = mcc.MissionControl()

# The LEDs are numbered from the bottom right to the top left.
def lampColor(led):
    r, g, b = pixels[led][:3]
    return "white" if b else "yellow" if r or g else None

def updateMissionControl():
    if idleclock == 3:
        elapsed = (time.time() - replayStart) * args.replay_speed
        missionControl.show(mcc.mission(replay, elapsed, mcc.getText, args.mission_time))
    elif idleclock in (2, 4) or not showHouse:
        missionControl.show({"screen": "lamps", "lamps": [lampColor(i) for i in range(num_pixels - 1, -1, -1)]})
    else:
        missionControl.show({"screen": "clock", "groups": homeAssistant.groups(time.time())})

def eventLoop():
    global idleclock
    didSomething = False
    replayOver = 0
    while True:
        #
        #gettemperature()
        #check_ntp()
        panelControl.poll()
        reentry.poll()
        updateMissionControl()
        if idleclock == 1:
            if keypressed == 0:
                # keep following the AGC while the clock is shown
                while s is not None and readFromAGC():
                    pass
            gettemperature()
            check_ntp()
            clock()
            if idleclock == 2:
                # a key has been pressed, show the AGC again
                agcRestore()
        elif idleclock == 3:
            while s is not None and readFromAGC():
                pass
            elapsed = (time.time() - replayStart) * args.replay_speed
            running = replay.tick(elapsed)
            if running:
                replayOver = time.time()
            # the last picture stays for a minute
            if get_char_keyboard_nonblock() != "" or time.time() > replayOver + 60:
                print("Replay ended, back to the clock")
                stopSound()
                returnToClock()
            time.sleep(PULSE)
        elif idleclock == 4:
            while s is not None and readFromAGC():
                pass
            reentryRound()
            time.sleep(PULSE)
        else:
            # a key has been pressed, which means we want to play with the AGC.
            if args.idle_minutes > 0 and time.time() > lastKeyTime + 60 * args.idle_minutes:
                print("No key pressed for a while, back to the clock")
                returnToClock()
                continue

            if not didSomething:
                time.sleep(PULSE)
            didSomething = False
            if connectToAGC() and readFromAGC():
                didSomething = True

            # Check for locally-generated data for which we must generate messages
            # to yaAGC over the socket.  In theory, the externalData list could contain
            # any number of channel operations, but in practice (at least for something
            # like a DSKY implementation) it will actually contain only 0 or 1 operations.
            externalData = inputsForAGC()
            if externalData == "":
                print("RSET pressed five times, back to the clock")
                returnToClock()
                continue
            for i in range(0, len(externalData)):
                if s is None:
                    break
                try:
                    packetize(externalData[i])
                except OSError:
                    disconnectAGC()
                    resetPacket()
                didSomething = True

eventLoop()

os._exit(0)
