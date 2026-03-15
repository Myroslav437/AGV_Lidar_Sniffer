import struct
import time


class Frame:
    def __init__(self):
        # struct = __import__('struct')

        self.data_raw = None
        self.id = None
        self.block = None
        self.scan = None
        self.total_lenght = None
        self.data_correct = None
        self.signals = None
        self.distance = []
        self.local_timestamp = None

    # sprawdzenie sumy kontrolnej
    def check(self):
        if self.total_lenght == len(self.data_raw):
            self.data_correct = 1
        else:
            self.data_correct = 0
            print('Data lost scan: {}, id: {}'.format(self.scan, self.id))
            return self.data_correct

    # rozbicie byte na bity
    def bin_str_to_array(self, b_str, bit_size):
        array = []
        if bit_size == 1:
            for x in range(8):
                array.append(int(b_str[x]))
        elif bit_size == 42:
            array.append(int(b_str[0:4], 2))
            array.append(int(b_str[4:8], 2))
        elif bit_size == 41:
            array.append(int(b_str[0:4], 2))
        return array

    # dekodowanie danych z ramki id 1
    def decode_id1(self):
        value = []
        for x in range(5):
            value.extend(self.bin_str_to_array(format(self.data_raw[22 + x], '08b'), 1))
        temp = struct.unpack('<I', self.data_raw[28:32])
        value.append(temp[0])

        value.extend(self.bin_str_to_array(format(self.data_raw[32], '08b'), 1))
        value.extend(self.bin_str_to_array(format(self.data_raw[33], '08b'), 42))
        value.extend(self.bin_str_to_array(format(self.data_raw[34], '08b'), 41))
        value.extend(self.bin_str_to_array(format(self.data_raw[35], '08b'), 1))
        value.extend(self.bin_str_to_array(format(self.data_raw[36], '08b'), 1))
        value.extend(self.bin_str_to_array(format(self.data_raw[37], '08b'), 42))
        value.extend(self.bin_str_to_array(format(self.data_raw[38], '08b'), 41))
        value.extend(self.bin_str_to_array(format(self.data_raw[39], '08b'), 1))
        temp = struct.unpack('<h', self.data_raw[40:42])
        value.append(temp[0])
        temp = struct.unpack('<h', self.data_raw[42:44])
        value.append(temp[0])
        temp = struct.unpack('<h', self.data_raw[44:46])
        value.append(temp[0])
        return value

    # dekodownie danych z ramki id6
    def decode_id6(self):
        for x in range(0, int(len(self.data_raw)) - 20, 2):
            temp = struct.unpack('<H', self.data_raw[20 + x:22 + x])
            if temp[0] > 60000:
                temp = [-1, 0]
            self.distance.append(temp[0])

    def receive_data(self, data):
        self.data_raw = data

    # dekodowanie ramki
    def decode(self):
        self.local_timestamp = time.time()
        decoded_header = struct.unpack('<iBbHBBBBHHI', self.data_raw[:20])
        self.id = decoded_header[-3]
        self.block = decoded_header[-2]
        self.scan = decoded_header[-1]
        self.total_lenght = decoded_header[0]
        self.check()

        if self.data_correct == 1:
            if self.id == 1:
                self.signals = Signals(self.decode_id1())
            elif self.id == 6:
                self.decode_id6()


# klasa z wszytstkimi generowanymi przez skaner sygnałami
class Signals:
    def __init__(self, decoded_signals):
        self.error = decoded_signals[0]
        self.alarm = decoded_signals[1]
        self.screen = decoded_signals[2]
        self.edm = decoded_signals[3]
        self.field_pair = decoded_signals[4]
        self.e_stop = decoded_signals[5]
        self.a_ossd = decoded_signals[6]
        self.b_ossd = decoded_signals[7]
        self.status_input_se = decoded_signals[8]
        self.mode_park = decoded_signals[9]
        self.r1 = decoded_signals[10]
        self.r2 = decoded_signals[11]
        self.r3 = decoded_signals[12]
        self.r4 = decoded_signals[13]
        self.a_ossd_wf = decoded_signals[14]
        self.b_ossd_wf = decoded_signals[15]
        self.f1 = decoded_signals[16]
        self.f2 = decoded_signals[17]
        self.f3 = decoded_signals[18]
        self.f4 = decoded_signals[19]
        self.f5 = decoded_signals[20]
        self.f6 = decoded_signals[21]
        self.f7 = decoded_signals[22]
        self.f8 = decoded_signals[23]
        self.f9 = decoded_signals[24]
        self.f10 = decoded_signals[25]
        self.res1 = decoded_signals[26]
        self.res2 = decoded_signals[27]
        self.ea1 = decoded_signals[28]
        self.ea2 = decoded_signals[29]
        self.ea3 = decoded_signals[30]
        self.ea4 = decoded_signals[31]
        self.se1 = decoded_signals[32]
        self.se2 = decoded_signals[33]
        self.pnp_npn = decoded_signals[34]
        self.a1 = decoded_signals[35]
        self.a2 = decoded_signals[36]
        self.a3 = decoded_signals[37]
        self.a4 = decoded_signals[38]
        self.meld = decoded_signals[39]
        self.scan_nr = decoded_signals[40]
        self.a_activ = decoded_signals[41]
        self.a_wf_vio = decoded_signals[42]
        self.a_pf_vio = decoded_signals[43]
        self.a_res = decoded_signals[44]
        self.a_clear_pf = decoded_signals[45]
        self.a_res_wf = decoded_signals[46]
        self.a_safe_wf_clear = decoded_signals[47]
        self.a_wf_is_pf = decoded_signals[48]
        self.a_bank_sel = decoded_signals[49]
        self.a_pair_sel_1 = decoded_signals[50]
        self.a_pair_sel_2 = decoded_signals[51]
        self.a_wf_vio_seg_1 = decoded_signals[52]
        self.a_wf_vio_seg_2 = decoded_signals[53]
        self.a_pf_vio_seg_1 = decoded_signals[54]
        self.a_pf_vio_seg_2 = decoded_signals[55]
        self.a_fp_sel_1 = decoded_signals[56]
        self.a_fp_sel_2 = decoded_signals[57]
        self.r5 = decoded_signals[58]
        self.r6 = decoded_signals[59]
        self.b_activ = decoded_signals[60]
        self.b_wf_vio = decoded_signals[61]
        self.b_pf_vio = decoded_signals[62]
        self.b_res = decoded_signals[63]
        self.b_clear_pf = decoded_signals[64]
        self.b_res_wf = decoded_signals[65]
        self.b_safe_wf_clea = decoded_signals[66]
        self.b_wf_is_pf = decoded_signals[67]
        self.b_bank_sel = decoded_signals[68]
        self.b_pair_sel_1 = decoded_signals[69]
        self.b_pair_sel_2 = decoded_signals[70]
        self.b_wf_vio_seg_1 = decoded_signals[71]
        self.b_wf_vio_seg_2 = decoded_signals[72]
        self.b_pf_vio_seg_1 = decoded_signals[73]
        self.b_pf_vio_seg_2 = decoded_signals[74]
        self.b_fp_sel_1 = decoded_signals[75]
        self.b_fp_sel_2 = decoded_signals[76]
        self.r7 = decoded_signals[77]
        self.r8 = decoded_signals[78]
        self.start_index = decoded_signals[79]
        self.stop_index = decoded_signals[80]
        self.index_interval = decoded_signals[81]
