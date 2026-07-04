import pytest
from app.worker.tasks import is_address_in_india

@pytest.mark.parametrize("address,expected", [
    ("12, Mahatma Gandhi Road, Bangalore, India", True),
    ("Tech Park, Noida, UP, 201301", True),
    ("1600 Amphitheatre Parkway, Mountain View, CA", False),
    ("London, Greater London, UK", False),
    ("", False),
    (None, False)
])
def test_is_address_in_india(address, expected):
    assert is_address_in_india(address) == expected
