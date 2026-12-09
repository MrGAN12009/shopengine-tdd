"""Compatibility imports and the original checkout demonstration."""

from shopengine import Store, money, quote

__all__ = ["Store", "money", "quote"]


if __name__ == "__main__":
    print("Checkout demo:", quote("1000", 2))
