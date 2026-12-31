from cart import total_with_discount


def test_ten_percent_off():
    assert total_with_discount(100, 10) == 90.0


def test_no_discount():
    assert total_with_discount(59.99, 0) == 59.99


def test_full_discount():
    assert total_with_discount(42, 100) == 0.0


def test_quarter_off():
    assert total_with_discount(200, 25) == 150.0
