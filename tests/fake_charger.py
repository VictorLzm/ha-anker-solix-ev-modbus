"""A fake charger (Modbus TCP) to try the integration without the real one. Standard library only.

Run: python tests/fake_charger.py [port]   (127.0.0.1:5020 by default), then type a command:
  start | stop | pause    the charge, as the car or the Anker app would do
  amps 32                 change the current limit behind Home Assistant's back
  refuse | accept         refuse every write, or accept them again
  reboot                  power cut during a charge: the session counters restart from 0
"""
import asyncio
import struct
import sys
import threading
import time

# Captured from a real A5191 (fw 1.0.6), idle, setpoint 16 A; serial number replaced by a fake one.
INP = [7, 16693, 12601, 12544, 0, 0, 0, 0, 0, 0, 0, 16693, 12601, 12628, 17747, 21552, 12336, 12336, 12544, 0, 0, 0, 0, 12590, 12334, 13870, 13824, 0, 0, 12590, 12334, 12334, 12288, 0, 0, 0, 7400, 0, 0, 0, 32, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2300, 0, 0, 3972, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12083, 0, 64986, 192, 0, 100, 0, 0, 1, 1]
HOLD = [0, 160, 0, 120, 60, 0]

FACTORY_AMPS = 32  # what the charger goes back to when nobody talks to it


class FakeCharger:
    def __init__(self) -> None:
        self.inp, self.hold = INP.copy(), HOLD.copy()
        self.refuse, self.clients, self.last_request, self.wh = False, set(), time.monotonic(), 0.0

    def _set(self, address: int, value: int, words: int = 1) -> None:
        for i in range(words):
            self.inp[address - 20000 + i] = value >> 16 * (words - 1 - i) & 0xFFFF

    def status(self, code: int) -> None:
        self._set(20097, code)
        self._set(20092, {0: 0, 2: 6}.get(code, 4))  # control pilot: no car, charging, car waiting
        self.tick(0)

    def start(self) -> None:
        if self.inp[97] not in (2, 3, 4):  # not a pause: a new session
            self.reboot()
        self.status(2)

    def reboot(self) -> None:
        self.wh = 0.0
        self._set(20082, 0, 2)
        self.tick(0)

    def tick(self, seconds: int = 1) -> None:
        if time.monotonic() - self.last_request > self.hold[3]:
            self.hold[1] = FACTORY_AMPS * 10
        charging = self.inp[97] == 2
        tenths = self.hold[1] if charging else 0
        watts = tenths * 23
        self.wh += watts * seconds / 3600
        self._set(20059, tenths)
        self._set(20062, watts, 2)
        self._set(20068, watts, 2)
        self._set(20084, int(self.wh), 2)
        if charging:
            self._set(20082, (self.inp[82] << 16 | self.inp[83]) + seconds, 2)

    def answer(self, pdu: bytes) -> bytes:
        self.last_request = time.monotonic()
        fc, address, value = struct.unpack(">BHH", pdu)
        regs, base = (self.inp, 20000) if fc == 4 else (self.hold, 21000)
        at = address - base
        if fc in (3, 4) and 0 <= at and at + value <= len(regs):
            return struct.pack(f">BB{value}H", fc, 2 * value, *regs[at:at + value])
        if fc == 6 and address in (21000, 21001) and not self.refuse:
            if address == 21001:
                self.hold[1] = value
            elif value == 1:
                self.start()
            elif value == 2:
                self.status(5)
            self.tick(0)
            return pdu
        return bytes([fc | 0x80, 4 if fc == 6 else 2])

    async def serve(self, reader, writer) -> None:
        if len(self.clients) >= 2:  # like the real one
            writer.close()
            return
        self.clients.add(writer)
        try:
            while True:
                head = await reader.readexactly(7)
                reply = self.answer(await reader.readexactly(struct.unpack(">H", head[4:6])[0] - 1))
                writer.write(head[:4] + struct.pack(">H", len(reply) + 1) + head[6:] + reply)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            self.clients.discard(writer)
            writer.close()

    def command(self, line: str) -> None:
        name, _, arg = line.strip().partition(" ")
        if name == "amps" and arg.isdigit():
            self.hold[1] = int(arg) * 10
        elif name in ("start", "reboot"):
            getattr(self, name)()
        elif name in ("stop", "pause"):
            self.status(5 if name == "stop" else 4)
        elif name in ("refuse", "accept"):
            self.refuse = name == "refuse"
        else:
            print("start | stop | pause | amps N | refuse | accept | reboot")
        self.tick(0)
        print(f"status {self.inp[97]}, limit {self.hold[1] / 10} A, {self.wh / 1000:.3f} kWh", flush=True)


async def main(port: int) -> None:
    charger, loop = FakeCharger(), asyncio.get_running_loop()
    await asyncio.start_server(charger.serve, "127.0.0.1", port)
    print(f"Fake charger on 127.0.0.1:{port}", flush=True)
    threading.Thread(daemon=True, target=lambda: [loop.call_soon_threadsafe(charger.command, l) for l in sys.stdin]).start()
    while True:
        await asyncio.sleep(1)
        charger.tick()


if __name__ == "__main__":
    try:
        asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 5020))
    except KeyboardInterrupt:
        pass
