from qrutils import QRConstructor, QREncoder, GF256


def main():
    encoder = QREncoder()
    gf256 = GF256()
    qr_constructor = QRConstructor()

    data = "Hello, World"

    codewords = encoder.encode(data)
    generator_poly = gf256.generate_generator_poly()
    error_correction_codewords = gf256.calculate_error_correction(
        gf256.message_poly(codewords), generator_poly)

    error_correction_codewords = [
        format(codeword, '08b') for codeword in error_correction_codewords]

    combined_codewords = "".join(codewords + error_correction_codewords)

    print("Data Codewords:", codewords)
    print("Generator Polynomial Coefficients:", generator_poly)
    print("Error Correction Codewords:", error_correction_codewords)
    print("Combined Codewords:", combined_codewords)

    qr_constructor.place_finder_patterns()
    qr_constructor.place_separator()
    qr_constructor.place_timing_pattern()
    qr_constructor.place_dark_module()
    qr_constructor.reserve_format_info()
    qr_constructor.place_data_bits(combined_codewords)
    qr_constructor.apply_mask_0()

    qr_constructor.place_format_info()

    qr_constructor.finalize_function_patterns()

    qr_matrix = qr_constructor.get_matrix()

    img = qr_constructor.matrix_to_image(qr_matrix)

    img.save("qr_code.png")

    print(qr_matrix)


if __name__ == "__main__":
    main()
