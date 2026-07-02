from PIL import Image


class QREncoder:
    def __init__(self):
        self.version = 1
        self.error_correction_level = 'L'
        self.mode = 'byte'
        self.mode_indicator = '0100'  # Mode indicator for byte mode
        self.data_codewords = []

    def encode(self, data):
        # Convert data to ISO 8859-1 encoding
        # Convert each byte to 8 bit binary string
        if (len(data) > 17):
            raise ValueError(
                "Data exceeds maximum length for version 1 QR code (17 bytes).")

        try:
            byte_data = data.encode('iso-8859-1')
        except UnicodeEncodeError:
            raise ValueError(
                "Data contains characters that cannot be encoded in ISO 8859-1.")
        binary_string = ''.join(format(byte, '08b') for byte in byte_data)

        # Add mode indicator (4 bits)
        binary_string = self.mode_indicator + \
            format(len(byte_data), '08b') + binary_string

        # Add terminator
        if len(binary_string) < 152:
            count = min(4, 152 - len(binary_string))
            binary_string += '0' * count
        # Pad to make the length a multiple of 8
        while len(binary_string) % 8 != 0:
            binary_string += '0'

        # Pad bytes
        while len(binary_string) < 152:
            binary_string += '11101100'  # Pad byte 1
            if len(binary_string) < 152:
                binary_string += '00010001'  # Pad byte 2

        # Split into 8-bit codewords
        self.data_codewords = [binary_string[i:i+8]
                               for i in range(0, len(binary_string), 8)]
        return self.data_codewords


class GF256:
    def __init__(self):
        self.exp_table = [0] * 256
        self.log_table = [0] * 256
        self._init_tables()

    def _init_tables(self):
        x = 1
        for i in range(256):
            self.exp_table[i] = x
            self.log_table[x] = i

            x <<= 1
            if x & 0x100:  # check if x exceeds 255
                x ^= 0x11d  # irreducible polynomial x^8 + x^4 + x^3 + x^2 + 1

    def g_add(self, a, b):
        return a ^ b

    def g_mult(self, a, b):
        if a == 0 or b == 0:
            return 0
        # b^(log(a) + log(b)) mod 255
        return self.exp_table[(self.log_table[a] + self.log_table[b]) % 255]

    def g_div(self, a, b):
        if b == 0:
            raise ValueError("Division by zero in GF(256)")
        if a == 0:
            return 0
        # b^(log(a) - log(b)) mod 255
        return self.exp_table[(self.log_table[a] - self.log_table[b]) % 255]

    def poly_add(self, p1, p2):
        max_length = max(len(p1), len(p2))
        p1 = [0] * (max_length - len(p1)) + p1
        p2 = [0] * (max_length - len(p2)) + p2

        return [self.g_add(a, b) for a, b in zip(p1, p2)]

    def poly_mult(self, p1, p2):
        result = [0] * (len(p1) + len(p2) - 1)
        for i in range(len(p1)):
            for j in range(len(p2)):
                result[i + j] = self.g_add(result[i + j],
                                           self.g_mult(p1[i], p2[j]))
        return result

    def generate_generator_poly(self, degree=7):
        g = [1]
        for i in range(degree):
            g = self.poly_mult(g, [1, self.exp_table[i]])
        return g

    def message_poly(self, data_codewords):
        return [int(codeword, 2) for codeword in data_codewords]

    def calculate_error_correction(self, msg_poly, generator_poly):

        msg_poly = msg_poly + [0] * (len(generator_poly) - 1)

        for i in range(len(msg_poly) - len(generator_poly) + 1):
            coef = msg_poly[i]
            if coef != 0:
                for j in range(len(generator_poly)):
                    msg_poly[i + j] = self.g_add(
                        msg_poly[i + j], self.g_mult(coef, generator_poly[j]))

        # Divide the message polynomial by the generator polynomial and return the remainder

        return msg_poly[-(len(generator_poly) - 1):]


class QRConstructor:
    def __init__(self):
        self.size = 21
        self.matrix = [[None] * self.size for _ in range(self.size)]
        self.version = 1
        self.format_info = "111011111000100"
        self.FORMAT_POS_1 = [
            (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5),
            (8, 7), (8, 8), (7, 8),
            (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)
        ]
        self.FORMAT_POS_2 = [
            (8, 20), (8, 19), (8, 18), (8, 17), (8, 16), (8, 15),
            (8, 14), (8, 13),
            (20, 8), (19, 8), (18, 8), (17, 8), (16, 8), (15, 8),
            (14, 8)
        ]

    def place_finder_patterns(self):
        patterns = [(0, 0), (self.size - 7, 0), (0, self.size - 7)]

        for (x, y) in patterns:
            for i in range(7):
                for j in range(7):
                    if (i in [0, 6] or j in [0, 6]) or (2 <= i <= 4 and 2 <= j <= 4):
                        self.matrix[y + j][x + i] = 1
                    else:
                        self.matrix[y + j][x + i] = 0

    def place_separator(self):
        for i in range(8):
            self.matrix[7][i] = 0
            self.matrix[i][7] = 0
            self.matrix[self.size - 8][i] = 0
            self.matrix[self.size - 8 + i][7] = 0
            self.matrix[i][self.size - 8] = 0
            self.matrix[7][self.size - 8 + i] = 0

    def place_timing_pattern(self):
        for i in range(self.size - 16):
            self.matrix[6][i + 8] = 1 if i % 2 == 0 else 0
            self.matrix[i + 8][6] = 1 if i % 2 == 0 else 0

    def place_dark_module(self):
        self.matrix[4*self.version + 9][8] = 1

    def reserve_format_info(self):
        for i in range(15):
            pos = self.FORMAT_POS_1[i]
            self.matrix[pos[0]][pos[1]] = 'F'

        for i in range(15):
            r, c = self.FORMAT_POS_2[i]
            self.matrix[r][c] = 'F'

    def place_format_info(self):
        bits = int(self.format_info, 2)

        for i in range(15):
            bit = (bits >> i) & 1

            if i < 6:
                self.matrix[i][8] = bit
            elif i < 8:
                self.matrix[i + 1][8] = bit
            else:
                self.matrix[self.size - 15 + i][8] = bit

        for i in range(15):
            bit = (bits >> i) & 1

            if i < 8:
                self.matrix[8][self.size - i - 1] = bit
            elif i < 9:
                self.matrix[8][15 - i - 1 + 1] = bit
            else:
                self.matrix[8][15 - i - 1] = bit

    def is_function_module(self, r, c):
        # finder zones (rough but sufficient for v1)
        if (r < 9 and c < 9):
            return True
        if (r < 9 and c >= self.size - 8):
            return True
        if (r >= self.size - 8 and c < 9):
            return True

        # separators around the three finder patterns
        if r == 7 and c < 8:
            return True
        if c == 7 and r < 8:
            return True
        if r == self.size - 8 and c < 8:
            return True
        if c == 7 and r >= self.size - 8:
            return True
        if c == self.size - 8 and r < 8:
            return True
        if r == 7 and c >= self.size - 8:
            return True

        # format information areas
        if (r, c) in self.FORMAT_POS_1 or (r, c) in self.FORMAT_POS_2:
            return True

        # dark module
        if (r, c) == (4 * self.version + 9, 8):
            return True

        # timing patterns
        if r == 6 or c == 6:
            return True

        return False

    def apply_mask_0(self):
        for r in range(self.size):
            for c in range(self.size):

                # skip function patterns
                if self.matrix[r][c] is None:
                    continue

                # assume reserved/function modules are already fixed (not None)
                if not self.is_function_module(r, c):

                    # ONLY data modules should be flipped
                    if (r + c) % 2 == 0:
                        self.matrix[r][c] ^= 1

    def place_data_bits(self, bits):
        bit_idx = 0
        row = self.size - 1
        inc = -1

        for col in range(self.size - 1, 0, -2):
            if col <= 6:
                col -= 1

            while True:
                for current_col in (col, col - 1):
                    if self.matrix[row][current_col] is None:
                        if bit_idx < len(bits):
                            self.matrix[row][current_col] = int(bits[bit_idx])
                        else:
                            self.matrix[row][current_col] = 0
                        bit_idx += 1

                row += inc

                if row < 0 or row >= self.size:
                    row -= inc
                    inc = -inc
                    break

    def finalize_function_patterns(self):
        self.matrix[6][6] = 1

    def get_matrix(self):
        return self.matrix

    def matrix_to_image(self, matrix, box_size=10, border=4):
        size = len(matrix)
        img_size = (size + border * 2) * box_size

        img = Image.new("RGB", (img_size, img_size), "white")
        pixels = img.load()

        for r in range(size):
            for c in range(size):

                val = matrix[r][c]

                # treat everything except 1 as white
                if val == 1:
                    color = (0, 0, 0)
                else:
                    color = (255, 255, 255)

                # draw scaled block
                start_x = (c + border) * box_size
                start_y = (r + border) * box_size

                for y in range(box_size):
                    for x in range(box_size):
                        pixels[start_x + x, start_y + y] = color

        return img
