import serial


class StageController:
    def __init__(self, port, baud=38400, timeout=5):
        self.ser = serial.Serial(port)
        self.ser.baudrate = baud
        self.ser.bytesize = serial.EIGHTBITS
        self.ser.parity = serial.PARITY_NONE
        self.ser.stopbits = serial.STOPBITS_ONE
        self.ser.timeout = timeout
        self.ser.rtscts = True
        self.positions = [0] * 8

    def _write(self, cmd):
        self.ser.write((cmd + "\r\n").encode())
        return self.ser.readline()

    def origin_all(self):
        return self._write("H:" + ",".join(["1"] * 8))

    def origin_axis(self, axis_index):
        payload = ["0"] * len(self.positions)
        payload[axis_index] = "1"
        self.positions[axis_index] = 0
        return self._write("H:" + ",".join(payload))

    def set_speed(self, axis_index, slow, fast, rate):
        return self._write(f"D:{axis_index},{int(slow)},{int(fast)},{int(rate)}")

    def move_abs(self, axis_index, value):
        self.positions[axis_index] = int(value)
        payload = ",".join(str(v) for v in self.positions)
        return self._write("A:" + payload)

    def close(self):
        self.ser.close()
